"""Offline regression tests for the Docker web control plane."""
import importlib
import hashlib
import json
import os
import tempfile
import threading
import unittest
from datetime import datetime, timezone
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import Mock, patch

import _test_environment  # noqa: F401 — isolate import-time token/data initialization
import webapp


def _checkpoint_fixture(sequence=2):
    unsigned = {
        "schema_version": 1, "sequence": sequence, "head": "a" * 64,
        "created_at": "2026-12-23T12:00:00+00:00",
    }
    checkpoint_id = hashlib.sha256(
        json.dumps(unsigned, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    ).hexdigest()
    return {**unsigned, "checkpoint_id": checkpoint_id}


class CommandsRedeemsHistoryRouteTests(unittest.TestCase):
    def test_history_endpoint_matches_only_its_exact_path(self):
        source = (Path(__file__).resolve().parents[1] / "webapp.py").read_text(encoding="utf-8")
        self.assertIn('elif request_target.path == "/api/v1/commands-redeems/history":', source)
        self.assertNotIn('self.path.startswith("/api/v1/commands-redeems/history")', source)


class TwitchModeratorOAuthLeastPrivilegeTests(unittest.TestCase):
    def test_moderation_oauth_uses_action_scoped_partial_grants(self):
        self.assertEqual(webapp.TWITCH_MODERATION_OAUTH.required_scopes, frozenset())
        self.assertIn("moderator:manage:banned_users", webapp.TWITCH_MODERATION_OAUTH.authorization_scopes)
        self.assertIn("moderator:manage:shoutouts", webapp.TWITCH_MODERATION_OAUTH.authorization_scopes)
        self.assertIn("moderator:manage:chat_messages", webapp.TWITCH_MODERATION_OAUTH.authorization_scopes)

class StandaloneNativeTwitchSettingsTests(unittest.TestCase):
    def test_legacy_provider_selector_and_streamerbot_url_are_no_longer_editable(self):
        for key, value in (("provider_mode", "compatibility"), ("stream_url", "ws://localhost:8080/"),
                           ("send_platform", "youtube"), ("bot_login", "oldbot")):
            with self.subTest(key=key), patch.object(webapp, "read_settings", return_value={}):
                with self.assertRaisesRegex(ValueError, "not editable"):
                    webapp.validate_settings({key: value})

    def test_native_broadcaster_identity_and_command_prefix_remain_editable(self):
        with patch.object(webapp, "read_settings", return_value={}):
            validated = webapp.validate_settings({
                "twitch_broadcaster_user_id": "123456789",
                "twitch_command_prefix": "?",
            })
        self.assertEqual(validated["twitch_broadcaster_user_id"], "123456789")
        self.assertEqual(validated["twitch_command_prefix"], "?")

    def test_native_setting_help_and_apply_metadata_match_only_supported_settings(self):
        help_groups = {
            key
            for keys in {
                "privacy": {"viewer_memory_enabled", "viewer_memory_retention_days", "usage_analytics_enabled"},
                "safety": {"chat_output_enabled", "event_reactions_enabled", "action_execution_enabled", "action_allowlist_json", "action_cooldown_seconds", "offline_mode", "proactive_enabled"},
                "events": {"stream_events_json", "event_response_events_json", "event_reaction_guidance_json", "event_reaction_cooldowns_json", "deduplicate_events", "event_dedup_window_seconds", "max_pending_replies", "stream_memory_enabled", "stream_memory_max_topics"},
                "inference": {"inference_timeout", "temperature", "top_p", "top_k", "repeat_penalty", "num_predict", "context_messages", "num_ctx", "model"},
                "personality": {"custom_instructions", "consent_prompts_enabled", "personality_state", "personality_preset", "personality_intensity", "trait_curiosity", "trait_humour", "trait_enthusiasm", "trait_sarcasm", "trait_friendliness", "trait_eccentricity", "response_length", "humour_level"},
                "proactive": {"proactive_quiet_period_seconds", "proactive_cooldown_seconds", "proactive_max_per_hour"},
                "connections": {"obs_websocket_host", "obs_websocket_port", "twitch_broadcaster_user_id", "twitch_command_prefix", "native_twitch_viewer_lookup_enabled"},
            }.values()
            for key in keys
        }
        self.assertEqual(help_groups, set(webapp.SAFE_SETTINGS))
        next_event = [
            webapp.setting_apply_info(key)["description"]
            for key in ("twitch_command_prefix", "event_response_events_json", "event_reaction_guidance_json", "event_reaction_cooldowns_json", "deduplicate_events", "event_dedup_window_seconds", "max_pending_replies", "stream_memory_enabled", "stream_memory_max_topics")
        ]
        self.assertEqual(len(set(next_event)), 1)

    def test_native_settings_are_restart_bound_and_legacy_fields_are_not_allowlisted(self):
        self.assertNotIn("provider_mode", webapp.SAFE_SETTINGS)
        self.assertNotIn("stream_url", webapp.SAFE_SETTINGS)
        self.assertNotIn("send_platform", webapp.SAFE_SETTINGS)
        self.assertNotIn("bot_login", webapp.SAFE_SETTINGS)
        self.assertIn("twitch_broadcaster_user_id", webapp.SETTING_RESTART_KEYS)
        self.assertNotIn("stream_events_json", webapp.SETTING_RESTART_KEYS)
        self.assertEqual(webapp.setting_apply_info("stream_events_json")["mode"], "next_event")
        self.assertEqual(webapp.setting_apply_info("twitch_broadcaster_user_id")["mode"], "runtime_restart")

    def test_safe_settings_migrates_provider_without_discarding_legacy_user_data(self):
        legacy = {"provider_mode": "compatibility", "stream_url": "ws://legacy:8080/",
                  "model": "kept-model", "native_twitch_viewer_lookup_enabled": False}
        with patch.object(webapp, "read_settings", side_effect=[legacy, legacy]), \
             patch.object(webapp, "atomic_save_settings") as save:
            result = webapp.safe_settings()
        self.assertEqual(result["model"], "kept-model")
        self.assertIs(result["native_twitch_viewer_lookup_enabled"], True)
        migrated = save.call_args.args[0]
        self.assertEqual(migrated["provider_mode"], "native_twitch")
        self.assertIs(migrated["native_twitch_viewer_lookup_enabled"], True)
        self.assertEqual(migrated["stream_url"], "ws://legacy:8080/")

    def test_external_streamerbot_panels_and_capability_routes_are_removed(self):
        root = Path(__file__).resolve().parents[1] / "web"
        html = (root / "index.html").read_text(encoding="utf-8")
        script = (root / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        backend = (root.parent / "webapp.py").read_text(encoding="utf-8")
        self.assertNotIn('id="streamerbot-guarded-actions"', html)
        self.assertNotIn('id="streamerbot-discovery"', html)
        self.assertNotIn("Optional Streamer.bot actions", html)
        self.assertNotIn("Optional Streamer.bot discovery", html)
        self.assertNotIn("refreshStreamerBotCapabilities", script)
        self.assertNotIn('self.path == "/api/v1/streamerbot/capabilities"', backend)
        self.assertNotIn("/api/v1/streamerbot/capabilities/refresh", backend)
        self.assertIn('self.path == "/api/v1/actions/native/execute"', backend)
        self.assertNotIn('self.path == "/api/v1/actions/execute"', backend)

    def test_dashboard_exposes_native_twitch_and_no_streamerbot_connection_editor(self):
        root = Path(__file__).resolve().parents[1] / "web"
        html = (root / "index.html").read_text(encoding="utf-8")
        script = (root / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertNotIn('id="provider-mode"', html)
        self.assertNotIn('id="stream-url"', html)
        self.assertIn('id="twitch-oauth-connect"', html)
        self.assertIn('id="twitch-broadcaster-oauth-connect"', html)
        self.assertIn('id="twitch-moderation-oauth-connect"', html)
        self.assertIn('closest("#twitch-moderation-oauth-connect")', script)
        self.assertIn("event.stopImmediatePropagation();", script)
        self.assertIn('id="twitch-broadcaster-user-id"', html)
        self.assertIn('id="twitch-command-prefix"', html)
        self.assertIn("currentNativeConnectionState", script)
        self.assertNotIn("currentStreamerBotConnectionState", script)

    def test_native_helix_viewer_lookup_cannot_be_disabled(self):
        with patch.object(webapp, "read_settings", return_value={}):
            with self.assertRaisesRegex(ValueError, "only supported viewer identity source"):
                webapp.validate_settings({"native_twitch_viewer_lookup_enabled": False})


    def test_any_settings_write_carries_forward_native_provider_migration(self):
        merged = webapp.validate_settings(
            {"twitch_command_prefix": "?"},
            current_settings={"provider_mode": "compatibility", "native_twitch_viewer_lookup_enabled": False},
        )
        self.assertEqual(merged["provider_mode"], "native_twitch")
        self.assertIs(merged["native_twitch_viewer_lookup_enabled"], True)
        self.assertEqual(merged["twitch_command_prefix"], "?")


class DashboardActivityTests(unittest.TestCase):
    def test_audit_feed_returns_only_timestamp_and_event(self):
        with tempfile.TemporaryDirectory() as directory:
            audit = Path(directory) / "audit.jsonl"
            audit.write_text(json.dumps({"timestamp": "2026-12-16T12:00:00+00:00", "event": "runtime_started", "metadata": {"secret": "must-not-appear"}}) + "\n", encoding="utf-8")
            with patch.object(webapp, "AUDIT_FILE", audit):
                result = webapp.read_recent_audit_events()
        self.assertEqual(result, [{"timestamp": "2026-12-16T12:00:00+00:00", "event": "runtime_started"}])
        self.assertNotIn("metadata", json.dumps(result))

    def test_recovery_audit_exposes_only_allowlisted_transaction_metadata(self):
        with tempfile.TemporaryDirectory() as directory:
            audit = Path(directory) / "audit.jsonl"
            records = [
                {"timestamp": "2026-12-23T12:00:00+00:00",
                 "event": "native_action_invocation_journal_restored",
                 "metadata": {"candidate_filename": "native_action_invocations-test.candidate",
                              "candidate_sha256": "a" * 64,
                              "backup_filename": "native_action_invocations-pre-restore-test.evidence",
                              "backup_sha256": "b" * 64,
                              "outcome": "installed_durability_confirmed",
                              "replayed": False,
                              "secret": "must-not-appear"}},
                {"timestamp": "2026-12-23T12:01:00+00:00",
                 "event": "runtime_started",
                 "metadata": {"secret": "must-not-appear"}},
            ]
            audit.write_text("".join(json.dumps(item) + "\n" for item in records), encoding="utf-8")
            with patch.object(webapp, "AUDIT_FILE", audit):
                result = webapp.read_recent_audit_events()
        self.assertEqual(len(result), 2)
        self.assertEqual(result[0]["event"], "runtime_started")
        recovery = result[1]
        self.assertEqual(recovery["event"], "native_action_invocation_journal_restored")
        self.assertEqual(recovery["metadata"]["candidate_sha256"], "a" * 64)
        self.assertEqual(recovery["metadata"]["backup_sha256"], "b" * 64)
        self.assertFalse(recovery["metadata"]["replayed"])
        self.assertNotIn("secret", json.dumps(result))

    def test_audit_writer_rejects_unbounded_or_untrusted_recovery_metadata(self):
        with tempfile.TemporaryDirectory() as directory:
            audit = Path(directory) / "audit.jsonl"
            with patch.object(webapp, "AUDIT_FILE", audit), patch.object(webapp, "DATA_DIR", Path(directory)):
                with self.assertRaises(ValueError):
                    webapp.append_audit_event("native_action_invocation_journal_restored",
                                              {"candidate_sha256": "not-a-digest"})
                with self.assertRaises(ValueError):
                    webapp.append_audit_event("native_action_invocation_journal_restored",
                                              {"secret": "not-allowlisted"})
                webapp.append_audit_event("native_action_invocation_journal_restored",
                                          {"candidate_sha256": "c" * 64,
                                           "outcome": "installed_durability_confirmed",
                                           "replayed": False})
            written = json.loads(audit.read_text().splitlines()[0])
            self.assertEqual(written["metadata"]["candidate_sha256"], "c" * 64)
            self.assertNotIn("secret", written["metadata"])

    def test_invocation_recovery_audit_endpoint_returns_only_recovery_events(self):
        with tempfile.TemporaryDirectory() as directory:
            audit = Path(directory) / "audit.jsonl"
            records = [
                {"timestamp": "2026-12-23T12:00:00+00:00",
                 "event": "runtime_started", "metadata": {}},
                {"timestamp": "2026-12-23T12:01:00+00:00",
                 "event": "native_action_invocation_journal_restore_started",
                 "metadata": {"candidate_filename": "native_action_invocations-test.candidate",
                              "candidate_sha256": "a" * 64, "preview_id": "b" * 64,
                              "active_sha256": "c" * 64, "replayed": False}},
            ]
            audit.write_text("".join(json.dumps(item) + "\n" for item in records), encoding="utf-8")
            with patch.object(webapp, "AUDIT_FILE", audit), patch.object(webapp, "WEB_AUTH_MODE", "lan"):
                captured, body = WaitressWSGIAdapterTests._request(
                    "/api/v1/actions/invocations/recovery-audit?limit=20")
            self.assertTrue(captured["status"].startswith("200 "), body.decode())
            result = json.loads(body)
            self.assertEqual(result["retained"], 1)
            self.assertEqual(len(result["records"]), 1)
            self.assertEqual(result["records"][0]["metadata"]["candidate_sha256"], "a" * 64)
            self.assertFalse(result["replayed"])

    def test_invocation_recovery_audit_endpoint_bounds_limit(self):
        with tempfile.TemporaryDirectory() as directory:
            audit = Path(directory) / "audit.jsonl"
            with patch.object(webapp, "AUDIT_FILE", audit), patch.object(webapp, "WEB_AUTH_MODE", "lan"):
                captured, body = WaitressWSGIAdapterTests._request(
                    "/api/v1/actions/invocations/recovery-audit?limit=99999")
            self.assertTrue(captured["status"].startswith("200 "), body.decode())
            self.assertEqual(json.loads(body)["limit"], 100)

    def test_recovery_audit_api_uses_independent_store_when_ordinary_log_is_damaged(self):
        from action_recovery_audit import RecoveryAuditStore
        with tempfile.TemporaryDirectory() as directory:
            recovery = RecoveryAuditStore(Path(directory) / "recovery.jsonl")
            recovery.append("native_action_invocation_journal_restored",
                            {"candidate_sha256": "a" * 64, "outcome": "installed_durability_confirmed",
                             "replayed": False})
            ordinary = Path(directory) / "audit.jsonl"
            ordinary.write_text("{damaged ordinary activity log", encoding="utf-8")
            with patch.object(webapp, "RECOVERY_AUDIT_STORE", recovery), \
                 patch.object(webapp, "AUDIT_FILE", ordinary), \
                 patch.object(webapp, "WEB_AUTH_MODE", "lan"):
                captured, body = WaitressWSGIAdapterTests._request(
                    "/api/v1/actions/invocations/recovery-audit?limit=20")
            self.assertTrue(captured["status"].startswith("200 "), body.decode())
            result = json.loads(body)
            self.assertEqual(result["integrity"], "verified")
            self.assertEqual(result["retained"], 1)
            self.assertEqual(result["records"][0]["metadata"]["candidate_sha256"], "a" * 64)
            self.assertFalse(result["replayed"])

    def test_recovery_audit_api_reports_integrity_failure_separately(self):
        from action_recovery_audit import RecoveryAuditStore
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "recovery.jsonl"
            recovery = RecoveryAuditStore(path)
            recovery.append("native_action_invocation_journal_restored", {})
            path.write_text(path.read_text().replace("journal_restored", "journal_tampered"))
            path.chmod(0o600)
            with patch.object(webapp, "RECOVERY_AUDIT_STORE", recovery), patch.object(webapp, "WEB_AUTH_MODE", "lan"):
                captured, body = WaitressWSGIAdapterTests._request("/api/v1/actions/invocations/recovery-audit")
            self.assertTrue(captured["status"].startswith("503 "), body.decode())
            self.assertEqual(json.loads(body)["integrity"], "failed")

    def test_recovery_event_is_durable_in_independent_store_before_ordinary_audit_append(self):
        from action_recovery_audit import RecoveryAuditStore
        with tempfile.TemporaryDirectory() as directory:
            recovery = RecoveryAuditStore(Path(directory) / "recovery.jsonl")
            with patch.object(webapp, "RECOVERY_AUDIT_STORE", recovery), \
                 patch.object(webapp, "_append_audit_event_locked", side_effect=OSError("ordinary log damaged")):
                with self.assertRaises(OSError):
                    webapp.append_audit_event("native_action_invocation_journal_restore_started",
                                              {"candidate_sha256": "b" * 64, "replayed": False})
            snapshot = recovery.snapshot()
            self.assertEqual(snapshot["retained"], 1)
            self.assertEqual(snapshot["records"][0]["metadata"]["candidate_sha256"], "b" * 64)

    def test_recovery_checkpoint_export_api_returns_current_chain_anchor(self):
        from action_recovery_audit import RecoveryAuditStore
        with tempfile.TemporaryDirectory() as directory:
            recovery = RecoveryAuditStore(Path(directory) / "recovery.jsonl")
            recovery.append("native_action_invocation_journal_restored", {"outcome": "installed"})
            with patch.object(webapp, "RECOVERY_AUDIT_STORE", recovery), patch.object(webapp, "WEB_AUTH_MODE", "lan"):
                captured, body = WaitressWSGIAdapterTests._request(
                    "/api/v1/actions/invocations/recovery-audit/checkpoint")
            self.assertTrue(captured["status"].startswith("200 "), body.decode())
            checkpoint = json.loads(body)["checkpoint"]
            self.assertEqual(checkpoint["sequence"], 1)
            self.assertEqual(checkpoint["head"], recovery.snapshot()["head"])

    def test_recovery_checkpoint_verify_api_detects_missing_anchor(self):
        from action_recovery_audit import RecoveryAuditStore
        with tempfile.TemporaryDirectory() as directory:
            recovery = RecoveryAuditStore(Path(directory) / "recovery.jsonl")
            recovery.append("native_action_invocation_journal_restored", {"outcome": "installed"})
            checkpoint = recovery.export_checkpoint()
            recovery.path.write_bytes(b"")
            recovery.path.chmod(0o600)
            payload = json.dumps({"checkpoint": checkpoint}).encode()
            with patch.object(webapp, "RECOVERY_AUDIT_STORE", recovery), patch.object(webapp, "WEB_AUTH_MODE", "lan"):
                captured, body = WaitressWSGIAdapterTests._request(
                    "/api/v1/actions/invocations/recovery-audit/checkpoint/verify",
                    method="POST", headers={"Content-Type": "application/json"}, body=payload)
            self.assertTrue(captured["status"].startswith("200 "), body.decode())
            result = json.loads(body)
            self.assertFalse(result["matched"])
            self.assertEqual(result["status"], "mismatch")

    def test_recovery_checkpoint_verify_api_rejects_malformed_checkpoint(self):
        payload = json.dumps({"checkpoint": {"schema_version": True}}).encode()
        with patch.object(webapp, "WEB_AUTH_MODE", "lan"):
            captured, body = WaitressWSGIAdapterTests._request(
                "/api/v1/actions/invocations/recovery-audit/checkpoint/verify",
                method="POST", headers={"Content-Type": "application/json"}, body=payload)
        self.assertTrue(captured["status"].startswith("400 "), body.decode())

    def test_recovery_checkpoint_dashboard_has_export_and_verification_controls(self):
        root = Path(__file__).resolve().parents[1] / "web"
        html = (root / "index.html").read_text(encoding="utf-8")
        script = (root / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn('id="actions-recovery-checkpoint-export"', html)
        self.assertIn('id="actions-recovery-checkpoint-input"', html)
        self.assertIn('id="actions-recovery-checkpoint-verify"', html)
        self.assertIn('id="actions-recovery-checkpoint-pin"', html)
        self.assertIn('id="actions-recovery-anchor-restore-preview"', html)
        self.assertIn('id="actions-recovery-anchor-restore"', html)
        self.assertIn('id="actions-recovery-audit-archive-export"', html)
        self.assertIn('id="actions-recovery-audit-archive-preview"', html)
        self.assertIn('id="actions-recovery-audit-archive-restore"', html)
        self.assertIn('id="actions-recovery-coordinated-preview"', html)
        self.assertIn('id="actions-recovery-coordinated-apply"', html)
        self.assertIn('id="actions-recovery-coordinated-continue-preview"', html)
        self.assertIn('id="actions-recovery-coordinated-continue"', html)
        self.assertIn('id="actions-recovery-coordinated-resolve-preview"', html)
        self.assertIn('id="actions-recovery-coordinated-resolve"', html)
        self.assertIn('id="actions-recovery-coordinated-inspection"', html)
        self.assertIn("Read-only diagnostics compare the durable progress marker", html)
        self.assertIn('/api/v1/actions/invocations/recovery-audit/coordinated-recovery/preview', script)
        self.assertIn('/api/v1/actions/invocations/recovery-audit/coordinated-recovery/apply', script)
        self.assertIn('/api/v1/actions/invocations/recovery-audit/coordinated-recovery/continue/preview', script)
        self.assertIn('/api/v1/actions/invocations/recovery-audit/coordinated-recovery/continue', script)
        self.assertIn("CONTINUE_COORDINATED_RECOVERY", script)
        self.assertIn('/api/v1/actions/invocations/recovery-audit/coordinated-recovery/resolve/preview', script)
        self.assertIn('/api/v1/actions/invocations/recovery-audit/coordinated-recovery/resolve', script)
        self.assertIn("FINALIZE_COORDINATED_RECOVERY", script)
        self.assertIn("state.coordinated_recovery", script)
        self.assertIn("state.coordinated_recovery_inspection", script)
        self.assertIn("automatic_resume:inspection.automatic_resume", script)
        self.assertIn("checkpoint delivery is blocked", script)
        self.assertIn("state.audit_chain_evidence", script)
        self.assertIn("Recovery audit-chain evidence", script)
        self.assertIn('/api/v1/actions/invocations/recovery-audit/archive/restore/preview', script)
        self.assertIn('/api/v1/actions/invocations/recovery-audit/archive/restore', script)
        self.assertIn('/api/v1/actions/invocations/recovery-audit/checkpoint/anchor/restore/preview', script)
        self.assertIn('/api/v1/actions/invocations/recovery-audit/checkpoint/anchor/restore', script)
        self.assertIn('/api/v1/actions/invocations/recovery-audit/checkpoint/anchor', script)
        self.assertIn('/api/v1/actions/invocations/recovery-audit/checkpoint', script)
        self.assertIn('/api/v1/actions/invocations/recovery-audit/checkpoint/verify', script)
        self.assertIn('URL.createObjectURL(blob)', script)

    def test_recovery_audit_append_attempts_external_delivery_after_local_persistence(self):
        from action_recovery_audit import RecoveryAuditStore
        with tempfile.TemporaryDirectory() as directory:
            store = RecoveryAuditStore(Path(directory) / "recovery.jsonl")
            publisher = Mock()
            publisher.snapshot.return_value = {"configured": True}
            with patch.object(webapp, "RECOVERY_AUDIT_STORE", store), \
                 patch.object(webapp, "RECOVERY_CHECKPOINT_PUBLISHER", publisher), \
                 patch.object(webapp, "AUDIT_FILE", Path(directory) / "activity.jsonl"):
                webapp.append_audit_event("native_action_invocation_journal_restored", {"outcome": "installed"})
            publisher.publish.assert_called_once()
            checkpoint = publisher.publish.call_args.args[0]
            self.assertEqual(checkpoint["sequence"], 1)
            self.assertEqual(checkpoint["head"], store.snapshot()["head"])

    def test_external_delivery_failure_does_not_undo_local_recovery_audit(self):
        from action_recovery_audit import RecoveryAuditStore
        with tempfile.TemporaryDirectory() as directory:
            store = RecoveryAuditStore(Path(directory) / "recovery.jsonl")
            publisher = Mock()
            publisher.snapshot.return_value = {"configured": True}
            publisher.publish.side_effect = OSError("receiver unavailable")
            with patch.object(webapp, "RECOVERY_AUDIT_STORE", store), \
                 patch.object(webapp, "RECOVERY_CHECKPOINT_PUBLISHER", publisher), \
                 patch.object(webapp, "AUDIT_FILE", Path(directory) / "activity.jsonl"):
                webapp.append_audit_event("native_action_invocation_journal_restored", {"outcome": "installed"})
            self.assertEqual(store.snapshot()["retained"], 1)

    def test_external_checkpoint_delivery_status_api_hides_destination_details(self):
        publisher = Mock()
        publisher.snapshot.return_value = {
            "configured": True, "delivery_state": "failed", "attempts": 2,
            "last_attempt_at": "2026-12-23T12:00:00+00:00",
            "last_success_at": None, "last_sequence": 1,
            "last_checkpoint_id": "a" * 64, "last_error_category": "timeout",
        }
        with patch.object(webapp, "RECOVERY_CHECKPOINT_PUBLISHER", publisher), patch.object(webapp, "WEB_AUTH_MODE", "lan"):
            captured, body = WaitressWSGIAdapterTests._request(
                "/api/v1/actions/invocations/recovery-audit/checkpoint/delivery")
        self.assertTrue(captured["status"].startswith("200 "), body.decode())
        result = json.loads(body)
        self.assertEqual(result["delivery_state"], "failed")
        self.assertNotIn("url", json.dumps(result))
        self.assertNotIn("secret", json.dumps(result))

    def test_external_checkpoint_delivery_retry_api_requires_confirmation(self):
        payload = json.dumps({"confirmation": "RETRY_EXTERNAL_CHECKPOINT_DELIVERY"}).encode()
        publisher = Mock()
        publisher.snapshot.return_value = {"configured": True}
        publisher.publish.return_value = {"configured": True, "delivery_state": "delivered"}
        store = Mock()
        checkpoint = _checkpoint_fixture(1)
        store.export_checkpoint.return_value = checkpoint
        outbox = Mock()
        outbox.snapshot.return_value = {"pending": None, "history": [], "history_retained": 0, "in_flight": False}
        with patch.object(webapp, "RECOVERY_CHECKPOINT_PUBLISHER", publisher), \
             patch.object(webapp, "RECOVERY_CHECKPOINT_OUTBOX", outbox), \
             patch.object(webapp, "RECOVERY_AUDIT_STORE", store), \
             patch.object(webapp, "_process_recovery_checkpoint_outbox_once", return_value=True), \
             patch.object(webapp, "WEB_AUTH_MODE", "lan"):
            captured, body = WaitressWSGIAdapterTests._request(
                "/api/v1/actions/invocations/recovery-audit/checkpoint/delivery/retry",
                method="POST", headers={"Content-Type": "application/json"}, body=payload)
        self.assertTrue(captured["status"].startswith("202 "), body.decode())
        outbox.enqueue.assert_called_once_with(checkpoint)

    def test_checkpoint_delivery_status_discovers_new_restore_temp_without_restart(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            artifact = root / (".recovery-checkpoint-outbox-restore-" + "c" * 32 + ".tmp")
            artifact.write_bytes(b"partial restore")
            outbox = Mock()
            outbox.snapshot.return_value = {"status": "healthy", "pending": None}
            publisher = Mock()
            publisher.snapshot.return_value = {"configured": False}
            with patch.object(webapp, "DATA_DIR", root), \
                 patch.object(webapp, "RECOVERY_CHECKPOINT_OUTBOX", outbox), \
                 patch.object(webapp, "RECOVERY_CHECKPOINT_PUBLISHER", publisher), \
                 patch.object(webapp, "inspect_coordinated_recovery_transaction", return_value={"disposition": "clear", "automatic_resume": False, "automatic_repair": False}), \
                 patch.object(webapp, "read_coordinated_recovery_transaction", return_value=None), \
                 patch.object(webapp, "WEB_AUTH_MODE", "lan"):
                captured, body = WaitressWSGIAdapterTests._request(
                    "/api/v1/actions/invocations/recovery-audit/checkpoint/delivery")
            self.assertTrue(captured["status"].startswith("200 "), body.decode())
            inventory = json.loads(body)["outbox_restore_temps"]
            self.assertEqual(inventory["status"], "detected")
            self.assertEqual(inventory["count"], 1)
            self.assertEqual(inventory["items"][0]["filename"], artifact.name)
            self.assertEqual(artifact.read_bytes(), b"partial restore")

    def test_checkpoint_delivery_status_includes_preserved_evidence_inventory(self):
        outbox = Mock()
        outbox.snapshot.return_value = {"status": "healthy", "pending": None}
        publisher = Mock()
        publisher.snapshot.return_value = {"configured": False}
        inventory = {"status": "detected", "count": 1, "truncated": False,
                     "items": [{"filename": "recovery-checkpoint-outbox-pre-restore-" + "a" * 16 + ".evidence",
                                "size_bytes": 64, "category": "preserved_pre_restore_evidence_unverified"}]}
        temp_inventory = {"status": "detected", "count": 1, "truncated": False,
                          "items": [{"filename": ".recovery-checkpoint-outbox-restore-" + "b" * 24 + ".tmp",
                                     "size_bytes": 128, "category": "abandoned_restore_temporary_unverified"}]}
        with patch.object(webapp, "RECOVERY_CHECKPOINT_OUTBOX", outbox), \
             patch.object(webapp, "RECOVERY_CHECKPOINT_PUBLISHER", publisher), \
             patch.object(webapp, "RECOVERY_CHECKPOINT_OUTBOX_EVIDENCE_INVENTORY", inventory), \
             patch.object(webapp, "inspect_interrupted_restore_temps", return_value=temp_inventory) as inventory_scan, \
             patch.object(webapp, "WEB_AUTH_MODE", "lan"):
            captured, body = WaitressWSGIAdapterTests._request(
                "/api/v1/actions/invocations/recovery-audit/checkpoint/delivery")
        self.assertTrue(captured["status"].startswith("200 "), body.decode())
        self.assertEqual(json.loads(body)["outbox_evidence"], inventory)
        self.assertEqual(json.loads(body)["outbox_restore_temps"], temp_inventory)
        inventory_scan.assert_called_once_with(webapp.DATA_DIR)
        inspection = json.loads(body)["coordinated_recovery_inspection"]
        self.assertIn(inspection["disposition"], {"clear", "restart_required", "completed", "operator_review_required", "marker_unavailable"})
        self.assertIn("automatic_resume", inspection)
        self.assertFalse(inspection["automatic_resume"])
        self.assertFalse(inspection["automatic_repair"])

    def test_checkpoint_delivery_status_preserves_unavailable_restore_temp_inventory(self):
        outbox = Mock()
        outbox.snapshot.return_value = {"status": "healthy", "pending": None}
        publisher = Mock()
        publisher.snapshot.return_value = {"configured": False}
        unavailable = {
            "status": "unavailable", "items": [], "count": None, "truncated": False,
            "category": "data_directory_scan_failed", "display_limit": 16, "scan_limit": 4096,
        }
        with patch.object(webapp, "RECOVERY_CHECKPOINT_OUTBOX", outbox), \
             patch.object(webapp, "RECOVERY_CHECKPOINT_PUBLISHER", publisher), \
             patch.object(webapp, "inspect_interrupted_restore_temps", return_value=unavailable), \
             patch.object(webapp, "WEB_AUTH_MODE", "lan"):
            captured, body = WaitressWSGIAdapterTests._request(
                "/api/v1/actions/invocations/recovery-audit/checkpoint/delivery")
        self.assertTrue(captured["status"].startswith("200 "), body.decode())
        payload = json.loads(body)
        self.assertEqual(payload["outbox_restore_temps"], unavailable)

    def test_checkpoint_outbox_backup_export_endpoint(self):
        outbox = Mock()
        outbox.export_backup.return_value = {"schema_version": 1, "backup_id": "a" * 64}
        with patch.object(webapp, "RECOVERY_CHECKPOINT_OUTBOX", outbox), \
             patch.object(webapp, "WEB_AUTH_MODE", "lan"):
            captured, body = WaitressWSGIAdapterTests._request(
                "/api/v1/actions/invocations/recovery-audit/checkpoint/outbox/backup")
        self.assertTrue(captured["status"].startswith("200 "), body.decode())
        self.assertEqual(json.loads(body)["backup_id"], "a" * 64)

    def test_checkpoint_outbox_restore_preview_endpoint(self):
        backup = {"schema_version": 1, "backup_id": "b" * 64}
        outbox = Mock()
        outbox.preview_restore.return_value = {"preview_id": "c" * 64, "replayed": False}
        with patch.object(webapp, "RECOVERY_CHECKPOINT_OUTBOX", outbox), \
             patch.object(webapp, "WEB_AUTH_MODE", "lan"):
            captured, body = WaitressWSGIAdapterTests._request(
                "/api/v1/actions/invocations/recovery-audit/checkpoint/outbox/restore/preview",
                method="POST", headers={"Content-Type": "application/json"},
                body=json.dumps({"backup": backup}).encode())
        self.assertTrue(captured["status"].startswith("200 "), body.decode())
        outbox.preview_restore.assert_called_once_with(backup)

    def test_unavailable_checkpoint_outbox_restore_api_preserves_corrupt_file(self):
        from recovery_checkpoint_outbox import RecoveryCheckpointOutbox, UnavailableRecoveryCheckpointOutbox
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = RecoveryCheckpointOutbox(root / "source.json")
            source.enqueue(_checkpoint_fixture())
            backup = source.export_backup()
            active = root / "recovery-checkpoint-outbox.json"
            original = b'{"corrupt":"keep exact bytes"'
            active.write_bytes(original)
            active.chmod(0o600)
            sentinel = UnavailableRecoveryCheckpointOutbox("integrity_or_schema_error", active)
            with patch.object(webapp, "RECOVERY_CHECKPOINT_OUTBOX", sentinel), \
                 patch.object(webapp, "RECOVERY_CHECKPOINT_OUTBOX_EVIDENCE_DIR", root / "recovery-checkpoint-outbox-recovery"), \
                 patch.object(webapp, "RECOVERY_CHECKPOINT_OUTBOX_EVIDENCE_INVENTORY", {"status": "clear", "items": [], "count": 0, "truncated": False}), \
                 patch.object(webapp, "append_audit_event"), \
                 patch.object(webapp, "WEB_AUTH_MODE", "lan"):
                captured, body = WaitressWSGIAdapterTests._request(
                    "/api/v1/actions/invocations/recovery-audit/checkpoint/outbox/restore/preview",
                    method="POST", headers={"Content-Type": "application/json"},
                    body=json.dumps({"backup": backup}).encode())
                self.assertTrue(captured["status"].startswith("200 "), body.decode())
                preview = json.loads(body)
                captured, body = WaitressWSGIAdapterTests._request(
                    "/api/v1/actions/invocations/recovery-audit/checkpoint/outbox/restore",
                    method="POST", headers={"Content-Type": "application/json"},
                    body=json.dumps({
                        "backup": backup, "preview_id": preview["preview_id"],
                        "confirmation": "RESTORE_VALIDATED_CHECKPOINT_OUTBOX",
                    }).encode())
            self.assertTrue(captured["status"].startswith("200 "), body.decode())
            result = json.loads(body)
            self.assertTrue(result["replaced_unavailable_outbox"])
            evidence = root / "recovery-checkpoint-outbox-recovery" / result["active_backup"]["filename"]
            self.assertEqual(evidence.read_bytes(), original)
            self.assertEqual(RecoveryCheckpointOutbox(active).snapshot()["pending"]["checkpoint"]["checkpoint_id"], "b" * 64)

    def test_unavailable_outbox_api_reports_post_replace_durability_uncertainty(self):
        import os
        from recovery_checkpoint_outbox import RecoveryCheckpointOutbox, UnavailableRecoveryCheckpointOutbox
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            active = root / "recovery-checkpoint-outbox.json"
            active.write_bytes(b"corrupt")
            active.chmod(0o600)
            evidence_dir = root / "recovery-checkpoint-outbox-recovery"
            evidence_dir.mkdir(mode=0o700)
            source = RecoveryCheckpointOutbox(root / "source.json")
            source.enqueue(_checkpoint_fixture())
            backup = source.export_backup()
            sentinel = UnavailableRecoveryCheckpointOutbox("integrity_or_schema_error", active)
            preview = sentinel.preview_restore(backup)
            real_fsync = os.fsync
            calls = {"count": 0}
            def fail_parent_sync(fd):
                calls["count"] += 1
                if calls["count"] == 4:
                    raise OSError("directory sync uncertain")
                return real_fsync(fd)
            with patch.object(webapp, "RECOVERY_CHECKPOINT_OUTBOX", sentinel), \
                 patch.object(webapp, "RECOVERY_CHECKPOINT_OUTBOX_EVIDENCE_DIR", evidence_dir), \
                 patch.object(webapp, "RECOVERY_CHECKPOINT_OUTBOX_EVIDENCE_INVENTORY", {"status": "clear", "items": [], "count": 0, "truncated": False}), \
                 patch.object(webapp, "append_audit_event"), \
                 patch.object(webapp, "WEB_AUTH_MODE", "lan"), \
                 patch("recovery_checkpoint_outbox.os.fsync", side_effect=fail_parent_sync):
                captured, body = WaitressWSGIAdapterTests._request(
                    "/api/v1/actions/invocations/recovery-audit/checkpoint/outbox/restore",
                    method="POST", headers={"Content-Type": "application/json"},
                    body=json.dumps({
                        "backup": backup, "preview_id": preview["preview_id"],
                        "confirmation": "RESTORE_VALIDATED_CHECKPOINT_OUTBOX",
                    }).encode())
            self.assertTrue(captured["status"].startswith("503 "), body.decode())
            result = json.loads(body)
            self.assertTrue(result["replacement_visible"])
            self.assertFalse(result["durability_confirmed"])
            self.assertTrue(result["restart_required"])
            self.assertFalse(result["replayed"])
            self.assertEqual(RecoveryCheckpointOutbox(active).snapshot()["pending"]["checkpoint"]["checkpoint_id"], "b" * 64)

    def test_checkpoint_outbox_restore_requires_exact_confirmation(self):
        backup = {"document_sha256": "d" * 64}
        outbox = Mock()
        outbox.restore_backup.return_value = {"restored": True, "replayed": False}
        with patch.object(webapp, "RECOVERY_CHECKPOINT_OUTBOX", outbox), \
             patch.object(webapp, "append_audit_event"), \
             patch.object(webapp, "WEB_AUTH_MODE", "lan"):
            captured, body = WaitressWSGIAdapterTests._request(
                "/api/v1/actions/invocations/recovery-audit/checkpoint/outbox/restore",
                method="POST", headers={"Content-Type": "application/json"},
                body=json.dumps({
                    "backup": backup, "preview_id": "e" * 64,
                    "confirmation": "RESTORE_VALIDATED_CHECKPOINT_OUTBOX",
                }).encode())
        self.assertTrue(captured["status"].startswith("200 "), body.decode())
        outbox.restore_backup.assert_called_once_with(backup, "e" * 64, confirmed=True)

    def test_exhausted_checkpoint_requeue_requires_exact_confirmation(self):
        payload = json.dumps({
            "confirmation": "REQUEUE_EXHAUSTED_RECOVERY_CHECKPOINT",
            "checkpoint_id": "b" * 64,
        }).encode()
        outbox = Mock()
        outbox.requeue_exhausted.return_value = {"queued": True, "sequence": 1}
        with patch.object(webapp, "RECOVERY_CHECKPOINT_OUTBOX", outbox), \
             patch.object(webapp, "WEB_AUTH_MODE", "lan"):
            captured, body = WaitressWSGIAdapterTests._request(
                "/api/v1/actions/invocations/recovery-audit/checkpoint/delivery/requeue",
                method="POST", headers={"Content-Type": "application/json"}, body=payload)
        self.assertTrue(captured["status"].startswith("202 "), body.decode())
        outbox.requeue_exhausted.assert_called_once_with("b" * 64, confirmed=True)

    def test_external_checkpoint_delivery_retry_rejects_bad_confirmation(self):
        payload = json.dumps({"confirmation": "retry"}).encode()
        with patch.object(webapp, "WEB_AUTH_MODE", "lan"):
            captured, body = WaitressWSGIAdapterTests._request(
                "/api/v1/actions/invocations/recovery-audit/checkpoint/delivery/retry",
                method="POST", headers={"Content-Type": "application/json"}, body=payload)
        self.assertTrue(captured["status"].startswith("400 "), body.decode())

    def test_checkpoint_delivery_dashboard_controls_and_packaging(self):
        root = Path(__file__).resolve().parents[1]
        html = (root / "web" / "index.html").read_text(encoding="utf-8")
        script = (root / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        dockerfile = (root / "Dockerfile").read_text(encoding="utf-8")
        compose = (root / "docker-compose.yml").read_text(encoding="utf-8")
        env_example = (root / ".env.example").read_text(encoding="utf-8")
        self.assertIn('id="actions-recovery-checkpoint-delivery-status"', html)
        self.assertIn('id="actions-recovery-checkpoint-delivery-retry"', html)
        self.assertIn('id="actions-recovery-outbox-export"', html)
        self.assertIn('id="actions-recovery-outbox-preview"', html)
        self.assertIn('id="actions-recovery-outbox-restore"', html)
        self.assertIn('id="actions-recovery-outbox-evidence-inventory"', html)
        self.assertIn("Preserved pre-restore outbox evidence detected", script)
        self.assertIn('/api/v1/actions/invocations/recovery-audit/checkpoint/delivery', script)
        self.assertIn('/api/v1/actions/invocations/recovery-audit/checkpoint/delivery/retry', script)
        self.assertIn("recovery_checkpoint_webhook.py", dockerfile)
        self.assertIn("recovery_checkpoint_outbox.py", dockerfile)
        self.assertIn("/api/v1/actions/invocations/recovery-audit/checkpoint/outbox/backup", script)
        self.assertIn("/api/v1/actions/invocations/recovery-audit/checkpoint/outbox/restore/preview", script)
        self.assertIn("/api/v1/actions/invocations/recovery-audit/checkpoint/outbox/restore", script)
        self.assertIn("There was no pre-existing active outbox file to preserve", script)
        self.assertIn("A verified external backup can now be previewed and restored below", script)
        self.assertIn("restored_restart_required", script)
        self.assertIn("RECOVERY_AUDIT_CHECKPOINT_WEBHOOK_URL", compose)
        runbook = (root / "docs" / "RECOVERY_CHECKPOINT_OUTBOX_RUNBOOK.md").read_text(encoding="utf-8")
        readme = (root / "README.md").read_text(encoding="utf-8")
        self.assertIn("## If the outbox is unavailable or restore durability is uncertain", runbook)
        self.assertIn("checkpoint outbox operator runbook", readme)
        self.assertIn("RECOVERY_AUDIT_CHECKPOINT_WEBHOOK_SECRET", env_example)

    def test_restore_temp_inventory_ui_explains_partial_scan_results(self):
        script = (Path(__file__).resolve().parents[1] / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn("Directory entries examined:", script)
        self.assertIn("16-file display limit or 4,096-entry scan-work limit", script)
        self.assertIn('restoreTempInventory.status==="clear"&&restoreTempInventory.truncated===true', script)
        self.assertIn("this is not a complete clean inventory", script)

    def test_dashboard_endpoint_is_authenticated_and_returns_operational_snapshot(self):
        payload = {"captured_at": "2026-12-16T12:00:00+00:00", "llama": {}, "runtime": {}, "gpu_telemetry": {"gpus": []}, "audit": []}
        with patch.object(webapp, "WEB_AUTH_MODE", "lan"), patch.object(webapp, "dashboard_activity_snapshot", return_value=payload):
            captured, body = WaitressWSGIAdapterTests._request("/api/v1/dashboard")
        self.assertTrue(captured["status"].startswith("200 "))
        self.assertEqual(json.loads(body), payload)

    def test_dashboard_endpoint_requires_authentication_in_token_mode(self):
        with patch.object(webapp, "WEB_AUTH_MODE", "token"):
            captured, body = WaitressWSGIAdapterTests._request("/api/v1/dashboard")
        self.assertTrue(captured["status"].startswith("401 "))
        self.assertEqual(json.loads(body), {"error": "Authentication required"})


    def test_native_twitch_workspace_has_no_retired_streamerbot_tab_identity(self):
        html = (Path(__file__).resolve().parents[1] / "web" / "index.html").read_text(encoding="utf-8")
        self.assertIn('id="tab-stream"', html)
        self.assertIn('aria-labelledby="tab-stream"', html)
        self.assertNotIn('tab-streamerbot', html)


    def test_live_dashboard_ui_contains_operational_sections_and_refresh(self):
        root = Path(__file__).resolve().parents[1] / "web"
        html = (root / "index.html").read_text(encoding="utf-8")
        app_js = (root / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        for contract in (
            'data-workspace-subnav="dashboard"',
            'id="live-dashboard"',
            'id="dashboard-gpu-list"',
            'id="dashboard-runtime-log"',
            'id="dashboard-bot-activity"',
            'id="dashboard-refresh"',
        ):
            with self.subTest(contract=contract):
                self.assertIn(contract, html)
        self.assertIn('api("/api/v1/dashboard")', app_js)





    def test_actions_editor_exposes_paginated_native_twitch_recent_followers(self):
        from pathlib import Path
        root = Path(__file__).resolve().parents[1]
        html = (root / "web" / "index.html").read_text(encoding="utf-8")
        script = (root / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn('value="twitch.channel.recent_followers"', html)
        self.assertIn('step.type==="twitch.channel.recent_followers"', script)
        self.assertIn('moderator:read:followers', script)
        self.assertIn('one bounded page of recent Twitch followers', script)
        self.assertIn('first:pageSize', script)
        self.assertIn('variable_name:output.value.trim()||"twitchRecentFollowers"', script)

    def test_actions_editor_supports_trigger_step_configuration_and_nested_groups(self):
        root = Path(__file__).resolve().parents[1] / "web"
        html = (root / "index.html").read_text(encoding="utf-8")
        script = (root / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn('id="actions-add-group"', html)
        self.assertIn('id="actions-add-trigger"', html)
        self.assertIn('Apply trigger config', script)
        self.assertIn('Apply step config', script)
        self.assertIn('Choose children randomly (weighted)', script)
        self.assertIn('state.targetGroupId', script)

    def test_native_twitch_runtime_status_exposes_stream_source_and_checked_time(self):
        from pathlib import Path
        script = Path("web/assets/js/app.js").read_text(encoding="utf-8")
        self.assertIn('runtime.runtime_start_settings?.provider_mode==="native_twitch"', script)
        self.assertIn('runtime.stream_state_source||"unknown"', script)
        self.assertIn('runtime.stream_state_checked_at', script)
        self.assertIn('Native Twitch connected · stream live', script)
        self.assertIn('source ${streamSource} · checked ${streamChecked}', script)

class NativeActionsEditorTests(unittest.TestCase):
    def test_native_chat_send_editor_exposes_message_template_and_platform_controls(self):
        from pathlib import Path
        root = Path(__file__).resolve().parents[1]
        script = (root / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn('step.type==="chat.send"||step.type==="chat.reply"', script)
        self.assertIn("verified message ID from the triggering Twitch chat event", script)
        self.assertIn("Chat message template", script)
        self.assertIn("Message (supports ${variable} interpolation)", script)
        self.assertIn('[["twitch","Twitch (native runtime)"]]', script)
        self.assertIn('message.maxLength=500', script)
        self.assertIn('step.config.bot===false?"false":"true"', script)
        self.assertIn('step.config.allow_sender_fallback===true', script)
        self.assertIn("Allow fallback to the other account only when this account is disconnected or lacks chat permission", script)
        self.assertNotIn('["youtube","YouTube"]', script)
        self.assertNotIn('["kick","Kick"]', script)

    def test_native_local_subaction_editors_are_typed_and_not_raw_json(self):
        from pathlib import Path
        script = (Path(__file__).resolve().parents[1] / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn('step.type==="delay"', script)
        self.assertIn('step.type==="variable.set"', script)
        self.assertIn('step.type==="variable.increment"', script)
        self.assertIn('step.type==="random.number"', script)
        self.assertIn('step.type==="action.run"', script)
        self.assertIn("Variable value as JSON", script)
        self.assertIn("Random result variable", script)
        self.assertIn("Nested action arguments JSON", script)

    def test_native_log_write_editor_has_message_and_level_controls(self):
        from pathlib import Path
        script = (Path(__file__).resolve().parents[1] / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn('step.type==="log.write"', script)
        self.assertIn("Log message (supports ${variable} interpolation)", script)
        self.assertIn('["warning","Warning"]', script)
        self.assertIn('["error","Error"]', script)

    def test_native_chat_trigger_editors_are_typed(self):
        from pathlib import Path
        script = (Path(__file__).resolve().parents[1] / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn('trigger.type==="chat.message"||trigger.type==="chat.command"', script)
        self.assertIn("Message contains (case-insensitive)", script)
        self.assertIn("Command token (for example !hello)", script)
        self.assertIn("Case-sensitive command matching", script)

    def test_native_reward_trigger_editor_exposes_typed_filters(self):
        from pathlib import Path
        root = Path(__file__).resolve().parents[1]
        script = (root / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn("Reward ID (exact)", script)
        self.assertIn("Redemption status", script)
        self.assertIn("Minimum reward cost", script)
        self.assertIn("User input contains (case-insensitive)", script)
        self.assertIn("Apply trigger filters", script)

    def test_editor_exposes_definition_crud_and_typed_workflow_controls(self):
        root = Path(__file__).resolve().parents[1] / "web"
        html = (root / "index.html").read_text(encoding="utf-8")
        script = (root / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        for control in ("actions-new", "actions-save", "actions-delete", "actions-duplicate", "actions-name",
                        "actions-group", "actions-trigger-type", "actions-add-trigger",
                        "actions-step-type", "actions-add-step", "actions-subactions"):
            with self.subTest(control=control):
                self.assertIn(f'id="{control}"', html)
        self.assertIn('api("/api/v1/actions/definitions"', script)
        self.assertIn('api("/api/v1/actions/definitions/save"', script)
        self.assertIn('api("/api/v1/actions/definitions/delete"', script)
        self.assertIn('api("/api/v1/actions/definitions/duplicate"', script)
        self.assertIn("no action was queued or executed", script)
        self.assertIn('id="actions-run"', html)
        self.assertIn('api("/api/v1/actions/native/execute"', script)
        self.assertIn("expected_revision:state.revision", script)

class NativeActionDefinitionApiContractTests(unittest.TestCase):
    def test_native_action_save_all_endpoint_is_registered_and_atomic(self):
        source = (Path(__file__).resolve().parents[1] / "webapp.py").read_text(encoding="utf-8")
        self.assertIn('"/api/v1/actions/definitions/save-all"', source)
        self.assertIn('if self.path == "/api/v1/actions/definitions/save-all":', source)
        self.assertIn("ACTION_DEFINITION_STORE.save_many(", source)
        self.assertIn('"native_action_definitions_saved"', source)

    def test_action_definition_routes_are_authenticated_and_revision_checked(self):
        source = (Path(__file__).resolve().parents[1] / "webapp.py").read_text(encoding="utf-8")
        self.assertIn('if self.path == "/api/v1/actions/definitions":', source)
        self.assertIn('if self.path == "/api/v1/actions/definitions/save":', source)
        self.assertIn('if self.path == "/api/v1/actions/definitions/delete":', source)
        self.assertIn('if self.path == "/api/v1/actions/definitions/duplicate":', source)
        self.assertIn('ACTION_DEFINITION_STORE.duplicate(', source)
        self.assertIn('"native_action_definition_duplicated"', source)
        self.assertIn('ACTION_DEFINITION_STORE.save(payload["action"], payload["expected_revision"])', source)
        self.assertIn('ACTION_DEFINITION_STORE.delete(payload["action_id"], payload["expected_revision"])', source)
        self.assertIn('"conflict": True', source)
        self.assertIn('if not self.authorized():', source)

    def test_action_definition_module_is_included_in_container_image(self):
        dockerfile = (Path(__file__).resolve().parents[1] / "Dockerfile").read_text(encoding="utf-8")
        self.assertIn("action_definitions.py", dockerfile)

class DockerImagePackagingTests(unittest.TestCase):
    def test_dockerfile_copies_every_new_runtime_module(self):
        dockerfile = (Path(__file__).resolve().parents[1] / "Dockerfile").read_text(encoding="utf-8")
        copy_lines = [line for line in dockerfile.splitlines() if line.startswith("COPY ") and line.endswith(" /app/")]
        copied = " ".join(copy_lines)
        for module in ("backup_manager.py", "backup_scheduler.py", "diagnostics.py", "safety_controls.py", "config_profiles.py", "setup_wizard.py", "hardware_detection.py", "prompt_lab.py", "capability_manager.py", "usage_analytics.py", "config_transfer.py", "update_manager.py", "character_profile.py", "network_access.py", "migration_manager.py", "model_parameters.py", "character_guide.py", "character_continuity.py"):
            with self.subTest(module=module):
                self.assertIn(module, copied)


class NativeActionInputPromptHTTPIntegrationTests(unittest.TestCase):
    def test_dashboard_lists_prompt_and_http_response_reaches_waiting_action(self):
        import time
        from types import SimpleNamespace
        from action_input_prompts import InputPromptBroker

        broker = InputPromptBroker()
        runtime = SimpleNamespace(
            native_action_service=SimpleNamespace(input_prompt_broker=broker)
        )
        outcome = {}
        cancellation = threading.Event()

        def request_input():
            outcome.update(broker.request(
                prompt="What should I call this segment?",
                input_type="text",
                required=True,
                timeout_seconds=6,
                cancellation=cancellation,
                execution_deadline=time.monotonic() + 6,
            ))

        worker = threading.Thread(target=request_input, daemon=True)
        with patch.object(webapp, "WEB_AUTH_MODE", "lan"), patch.object(webapp, "RUNTIME", runtime):
            worker.start()
            pending = None
            deadline = time.monotonic() + 2
            while time.monotonic() < deadline:
                captured, body = WaitressWSGIAdapterTests._request("/api/v1/actions/prompts")
                self.assertTrue(captured["status"].startswith("200 "), body.decode())
                payload = json.loads(body)
                if payload["prompts"]:
                    pending = payload["prompts"][0]
                    break
                time.sleep(0.01)

            self.assertIsNotNone(pending, "waiting action prompt was not exposed to dashboard")
            self.assertEqual(pending["prompt"], "What should I call this segment?")
            captured, body = WaitressWSGIAdapterTests._request(
                "/api/v1/actions/prompts/respond",
                method="POST",
                headers={"Content-Type": "application/json"},
                body=json.dumps({
                    "prompt_id": pending["prompt_id"],
                    "value": "Late Night Build",
                }).encode(),
            )
            self.assertTrue(captured["status"].startswith("200 "), body.decode())
            worker.join(timeout=2)

        self.assertFalse(worker.is_alive(), "action worker did not receive dashboard response")
        self.assertEqual(outcome, {"status": "answered", "value": "Late Night Build"})

    def test_dashboard_cancel_releases_waiting_action_through_http(self):
        import time
        from types import SimpleNamespace
        from action_input_prompts import InputPromptBroker

        broker = InputPromptBroker()
        runtime = SimpleNamespace(
            native_action_service=SimpleNamespace(input_prompt_broker=broker)
        )
        outcome = {}
        cancellation = threading.Event()

        def request_input():
            outcome.update(broker.request(
                prompt="Confirm the next action",
                input_type="boolean",
                required=True,
                timeout_seconds=6,
                cancellation=cancellation,
                execution_deadline=time.monotonic() + 6,
            ))

        worker = threading.Thread(target=request_input, daemon=True)
        with patch.object(webapp, "WEB_AUTH_MODE", "lan"), patch.object(webapp, "RUNTIME", runtime):
            worker.start()
            pending = None
            deadline = time.monotonic() + 2
            while time.monotonic() < deadline:
                captured, body = WaitressWSGIAdapterTests._request("/api/v1/actions/prompts")
                self.assertTrue(captured["status"].startswith("200 "), body.decode())
                prompts = json.loads(body)["prompts"]
                if prompts:
                    pending = prompts[0]
                    break
                time.sleep(0.01)

            self.assertIsNotNone(pending, "waiting action prompt was not exposed to dashboard")
            captured, body = WaitressWSGIAdapterTests._request(
                "/api/v1/actions/prompts/cancel",
                method="POST",
                headers={"Content-Type": "application/json"},
                body=json.dumps({"prompt_id": pending["prompt_id"]}).encode(),
            )
            self.assertTrue(captured["status"].startswith("200 "), body.decode())
            self.assertEqual(json.loads(body), {"cancelled": True})
            worker.join(timeout=2)

        self.assertFalse(worker.is_alive(), "action worker did not receive dashboard cancellation")
        self.assertEqual(outcome, {"status": "dismissed", "value": None})

    def test_prompt_response_rejects_stale_prompt_with_conflict(self):
        from types import SimpleNamespace
        from action_input_prompts import InputPromptBroker

        runtime = SimpleNamespace(
            native_action_service=SimpleNamespace(input_prompt_broker=InputPromptBroker())
        )
        with patch.object(webapp, "WEB_AUTH_MODE", "lan"), patch.object(webapp, "RUNTIME", runtime):
            captured, body = WaitressWSGIAdapterTests._request(
                "/api/v1/actions/prompts/respond",
                method="POST",
                headers={"Content-Type": "application/json"},
                body=json.dumps({
                    "prompt_id": "A" * 24,
                    "value": "stale",
                }).encode(),
            )
        self.assertTrue(captured["status"].startswith("409 "), body.decode())
        self.assertIn("no longer pending", json.loads(body)["error"])


class CommandRedeemSafeRetryHTTPIntegrationTests(unittest.TestCase):
    def _post(self, dispatch, current_profile, *, audit_failure=False):
        from types import SimpleNamespace
        store = Mock()
        store.get.return_value = current_profile
        runtime = SimpleNamespace(command_redeem_dispatch=dispatch)
        with patch.object(webapp, "WEB_AUTH_MODE", "lan"), \
             patch.object(webapp, "RUNTIME", runtime), \
             patch.object(webapp, "COMMAND_REDEEM_PROFILE_STORE", store), \
             patch.object(webapp, "append_audit_event") as audit:
            if audit_failure:
                audit.side_effect = OSError("audit storage unavailable")
            captured, body = WaitressWSGIAdapterTests._request(
                "/api/v1/commands-redeems/retry-safe-delivery",
                method="POST",
                headers={"Content-Type": "application/json"},
                body=json.dumps({"provider_event_id": "delivery-123"}).encode(),
            )
        return captured, json.loads(body), store, audit

    def test_http_safe_retry_uses_latest_profile_and_queues_retained_delivery(self):
        current_profile = {"kind": "command", "id": "hello", "output": "repaired"}
        dispatch = Mock()
        dispatch.safe_retry_candidate.return_value = {
            "kind": "command", "profile_id": "hello",
        }
        dispatch.retry_safe_delivery.return_value = (True, "queued")

        captured, body, store, audit = self._post(dispatch, current_profile)

        self.assertTrue(captured["status"].startswith("202 "), body)
        self.assertEqual(body, {"accepted": True, "outcome": "queued", "audit_recorded": True})
        store.get.assert_called_once_with("command", "hello")
        dispatch.safe_retry_candidate.assert_called_once_with("delivery-123")
        dispatch.retry_safe_delivery.assert_called_once_with(
            "delivery-123", raw_profile=current_profile,
        )
        audit.assert_called_once_with(
            "command_redeem_safe_retry_queued", {"outcome": "queued"},
        )

    def test_http_safe_retry_stays_accepted_when_secondary_audit_write_fails(self):
        current_profile = {"kind": "command", "id": "hello", "output": "repaired"}
        dispatch = Mock()
        dispatch.safe_retry_candidate.return_value = {
            "kind": "command", "profile_id": "hello",
        }
        dispatch.retry_safe_delivery.return_value = (True, "queued")

        captured, body, store, audit = self._post(
            dispatch, current_profile, audit_failure=True,
        )

        self.assertTrue(captured["status"].startswith("202 "), body)
        self.assertEqual(body, {
            "accepted": True, "outcome": "queued", "audit_recorded": False,
        })
        dispatch.retry_safe_delivery.assert_called_once_with(
            "delivery-123", raw_profile=current_profile,
        )
        audit.assert_called_once()

    def test_http_safe_retry_does_not_dispatch_when_saved_profile_was_deleted(self):
        dispatch = Mock()
        dispatch.safe_retry_candidate.return_value = {
            "kind": "redeem", "profile_id": "reward-1",
        }

        captured, body, store, audit = self._post(dispatch, None)

        self.assertTrue(captured["status"].startswith("409 "), body)
        self.assertEqual(body["outcome"], "profile_not_found")
        store.get.assert_called_once_with("redeem", "reward-1")
        dispatch.retry_safe_delivery.assert_not_called()
        audit.assert_not_called()


class WaitressWSGIAdapterTests(unittest.TestCase):
    @staticmethod
    def _request(path, method="GET", headers=None, body=b""):
        from io import BytesIO
        from wsgiref.util import setup_testing_defaults

        environ = {}
        setup_testing_defaults(environ)
        from urllib.parse import urlsplit
        parsed = urlsplit(path)
        environ.update({
            "REQUEST_METHOD": method,
            "PATH_INFO": parsed.path,
            "QUERY_STRING": parsed.query,
            "SERVER_NAME": "127.0.0.1",
            "HTTP_HOST": "127.0.0.1",
            "REMOTE_ADDR": "127.0.0.1",
            "REMOTE_PORT": "43210",
            "wsgi.input": BytesIO(body),
            "CONTENT_LENGTH": str(len(body)),
        })
        for key, value in (headers or {}).items():
            environ["HTTP_" + key.upper().replace("-", "_")] = value
        captured = {}
        def start_response(status, response_headers, exc_info=None):
            captured["status"] = status
            captured["headers"] = dict(response_headers)
        response = b"".join(webapp.application(environ, start_response))
        return captured, response

    def test_membership_group_dashboard_has_actions_navigation_and_controls(self):
        root = Path(__file__).resolve().parents[1] / "web"
        html = (root / "index.html").read_text(encoding="utf-8")
        script = (root / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn('data-workspace-panel-link="actions-membership-groups"', html)
        self.assertIn('id="membership-group-create"', html)
        self.assertIn('id="membership-group-list"', html)
        self.assertIn('"/api/v1/membership-groups"', script)
        self.assertIn('expected_revision:revision', script)

    def test_membership_group_dashboard_api_lists_and_mutates_with_revision_checks(self):
        from types import SimpleNamespace
        from membership_groups import MembershipGroupStore
        with tempfile.TemporaryDirectory() as directory:
            store = MembershipGroupStore(Path(directory) / "groups.json")
            runtime = SimpleNamespace(native_action_service=SimpleNamespace(membership_group_store=store))
            with patch.object(webapp, "WEB_AUTH_MODE", "lan"), patch.object(webapp, "RUNTIME", runtime):
                created, body = self._request(
                    "/api/v1/membership-groups", method="POST",
                    headers={"Content-Type": "application/json"},
                    body=json.dumps({"action": "create", "name": "VIP", "expected_revision": 0}).encode(),
                )
                self.assertTrue(created["status"].startswith("200 "), body.decode())
                result = json.loads(body)
                group_id = result["result"]["id"]
                revision = result["revision"]
                listed, body = self._request("/api/v1/membership-groups")
                self.assertTrue(listed["status"].startswith("200 "), body.decode())
                self.assertEqual(json.loads(body)["groups"][0]["id"], group_id)
                conflict, body = self._request(
                    "/api/v1/membership-groups", method="POST",
                    headers={"Content-Type": "application/json"},
                    body=json.dumps({"action": "rename", "group_id": group_id,
                                     "name": "VIPs", "expected_revision": 0}).encode(),
                )
                self.assertTrue(conflict["status"].startswith("409 "), body.decode())
                renamed, body = self._request(
                    "/api/v1/membership-groups", method="POST",
                    headers={"Content-Type": "application/json"},
                    body=json.dumps({"action": "rename", "group_id": group_id,
                                     "name": "VIPs", "expected_revision": revision}).encode(),
                )
                self.assertTrue(renamed["status"].startswith("200 "), body.decode())
                self.assertEqual(store.snapshot()["groups"][group_id]["name"], "VIPs")

    def test_health_probe_runs_through_wsgi_adapter(self):
        captured, body = self._request("/healthz")
        self.assertTrue(captured["status"].startswith("200 "))
        self.assertEqual(json.loads(body), {"status": "ok"})
        self.assertEqual(captured["headers"]["Content-Type"], "application/json; charset=utf-8")


    def test_standalone_health_does_not_probe_legacy_streamerbot_host(self):
        with patch.object(webapp, "tcp_check", side_effect=AssertionError("legacy host probe")):
            captured, body = self._request("/api/health")
        self.assertTrue(captured["status"].startswith("200 "), body.decode())
        payload = json.loads(body)
        self.assertNotIn("streamerbot", payload)

    def test_api_authentication_is_preserved_in_wsgi_adapter(self):
        with patch.object(webapp, "WEB_AUTH_MODE", "token"):
            captured, body = self._request("/api/health")
        self.assertTrue(captured["status"].startswith("401 "))
        self.assertEqual(json.loads(body), {"error": "Authentication required"})

    def test_viewer_fact_endpoint_filters_and_returns_source_provenance(self):
        record = {
            "12345": {
                "interests": ["astronomy", "cooking"],
                "fact_provenance": [
                    {"field": "interests", "value": "astronomy", "origin": "viewer_explicit",
                     "source_message": "I love astronomy.", "observed_at": 1700000000,
                     "confidence": 0.9, "status": "active"},
                    {"field": "interests", "value": "cooking", "origin": "viewer_explicit",
                     "source_message": "I enjoy cooking.", "observed_at": 1700000001,
                     "confidence": 0.9, "status": "active"},
                ],
            },
        }
        with patch("webapp.read_viewer_memory", return_value=record):
            captured, body = self._request(
                "/api/v1/viewer-facts?user_id=12345&q=astronomy",
                headers={"Authorization": "Bearer " + webapp.TOKEN},
            )
        self.assertTrue(captured["status"].startswith("200 "))
        payload = json.loads(body)
        self.assertEqual(payload["profile"]["interests"], ["astronomy", "cooking"])
        self.assertEqual(len(payload["facts"]), 1)
        self.assertEqual(payload["facts"][0]["source_message"], "I love astronomy.")

    def test_viewer_fact_endpoint_requires_numeric_stable_id(self):
        captured, body = self._request(
            "/api/v1/viewer-facts?user_id=alice",
            headers={"Authorization": "Bearer " + webapp.TOKEN},
        )
        self.assertTrue(captured["status"].startswith("400 "))
        self.assertIn("invalid", json.loads(body)["error"])

    def test_wsgi_adapter_rejects_non_local_host(self):
        captured, body = self._request("/healthz", headers={"Host": "attacker.example"})
        self.assertTrue(captured["status"].startswith("421 "))
        self.assertIn("local address", json.loads(body)["error"])

    def test_wsgi_adapter_rejects_unsupported_methods(self):
        captured, body = self._request("/healthz", method="TRACE")
        self.assertTrue(captured["status"].startswith("405 "))
        self.assertEqual(captured["headers"]["Allow"], "GET, POST, DELETE")
        self.assertEqual(json.loads(body), {"error": "Method not allowed"})

    def test_production_bootstrap_uses_waitress_not_http_server(self):
        source = (Path(__file__).resolve().parents[1] / "webapp.py").read_text(encoding="utf-8")
        self.assertIn("from waitress import serve", source)
        self.assertIn("serve(application, host=HOST, port=PORT", source)
        self.assertNotIn("ThreadingHTTPServer((HOST, PORT)", source)

    def test_http_server_audit_records_waitress_migration_as_complete(self):
        audit = (Path(__file__).resolve().parents[1] / "docs" / "CODE_AUDIT_AND_COMPONENT_COMPLIANCE.md").read_text(encoding="utf-8")
        self.assertIn("**Replace the standard-library HTTP server before broader exposure.** Completed:", audit)
        self.assertIn("production startup imports and runs Waitress", audit)
        self.assertNotIn("- [ ] **Replace the standard-library HTTP server before broader exposure.**", audit)

    def test_server_sent_events_are_streamed_as_separate_wsgi_chunks(self):
        from io import BytesIO
        from wsgiref.util import setup_testing_defaults

        environ = {}
        setup_testing_defaults(environ)
        environ.update({
            "REQUEST_METHOD": "GET",
            "PATH_INFO": "/api/v1/events",
            "HTTP_HOST": "127.0.0.1",
            "HTTP_AUTHORIZATION": "Bearer " + webapp.TOKEN,
            "REMOTE_ADDR": "127.0.0.1",
            "wsgi.input": BytesIO(),
        })
        captured = {}
        def start_response(status, headers, exc_info=None):
            captured["status"] = status
            captured["headers"] = dict(headers)
        stream = webapp.application(environ, start_response)
        self.assertTrue(captured["status"].startswith("200 "))
        self.assertEqual(captured["headers"]["Content-Type"], "text/event-stream; charset=utf-8")
        self.assertNotIn("Content-Length", captured["headers"])
        try:
            first_event = next(stream)
            self.assertTrue(first_event.startswith(b"data: "))
            self.assertTrue(first_event.endswith(b"\n\n"))
        finally:
            stream.close()


class WebSettingsTests(unittest.TestCase):
    def setUp(self):
        self.settings_path = webapp.SETTINGS_FILE
        self.original = self.settings_path.read_text(encoding="utf-8") if self.settings_path.exists() else None
        self.settings_path.parent.mkdir(parents=True, exist_ok=True)
        self.settings_path.write_text('{"bot_login":"saint_prototype_nr5"}', encoding="utf-8")

    def tearDown(self):
        if self.original is None:
            self.settings_path.unlink(missing_ok=True)
        else:
            self.settings_path.write_text(self.original, encoding="utf-8")

    def test_profile_update_apply_and_delete_share_configuration_transaction_lock(self):
        source = (Path(__file__).resolve().parents[1] / "webapp.py").read_text(encoding="utf-8")
        update = source.index('if action == "update" and set(payload)')
        update_lock = source.index("with SETTINGS_LOCK:", update)
        update_save = source.index("result = save_profile(", update_lock)
        self.assertLess(update_lock, update_save)
        apply = source.index('if action == "apply" and set(payload)')
        apply_lock = source.index("with application_data_snapshot_lock():", apply)
        apply_read = source.index("profile = read_profile(DATA_DIR, profile_id)", apply_lock)
        apply_write = source.index("atomic_save_settings(candidate)", apply_read)
        self.assertLess(apply_lock, apply_read)
        self.assertLess(apply_read, apply_write)
        delete = source.index('if action == "delete" and set(payload)')
        delete_lock = source.index("with SETTINGS_LOCK:", delete)
        delete_call = source.index("delete_profile(DATA_DIR, profile_id", delete_lock)
        self.assertLess(delete_lock, delete_call)
    def test_configuration_import_snapshot_validation_and_apply_share_one_lock(self):
        source = (Path(__file__).resolve().parents[1] / "webapp.py").read_text(encoding="utf-8")
        post_start = source.index("    def do_POST(self):")
        route = source.index('if self.path == "/api/v1/config/import":', post_start)
        route_end = source.find('            if self.path == "', route + 1)
        block = source[route:route_end if route_end >= 0 else len(source)]
        lock = block.index("with application_data_snapshot_lock():")
        snapshot = block.index("current_settings = read_settings(strict=True)")
        validation = block.index("validated = validate_configuration_import(")
        preview = block.index('if payload["action"] == "preview":')
        backup = block.index("checkpoint = create_backup(DATA_DIR)")
        apply_write = block.index('atomic_save_settings(validated["settings"])')
        self.assertLess(lock, snapshot)
        self.assertLess(snapshot, validation)
        self.assertLess(validation, preview)
        self.assertLess(preview, backup)
        self.assertLess(backup, apply_write)
        self.assertEqual(block.count("with application_data_snapshot_lock():"), 1)
    def test_remaining_configuration_mutations_share_dashboard_lock(self):
        source = (Path(__file__).resolve().parents[1] / "webapp.py").read_text(encoding="utf-8")
        post_start = source.index("    def do_POST(self):")
        cases = [
            ('if self.path == "/api/v1/models/parameters":', "parameters = save_model_parameters("),
            ('if self.path == "/api/v1/character/profile":', "result = save_character_profile(DATA_DIR, payload[\"profile\"])"),
            ('if self.path == "/api/v1/character/profile/restore":', "result = restore_character_profile_version("),
            ('if self.path == "/api/v1/hardware":', "settings = save_hardware_settings("),
        ]
        for route_marker, mutation in cases:
            with self.subTest(route=route_marker):
                start = source.index(route_marker, post_start)
                end = source.find('            if self.path == "', start + len(route_marker))
                block = source[start:end if end >= 0 else len(source)]
                lock_markers = ("with INFERENCE_APPLY_LOCK, SETTINGS_LOCK:", "with SETTINGS_LOCK:")
                lock_positions = [block.find(marker) for marker in lock_markers if block.find(marker) >= 0]
                self.assertTrue(lock_positions, "configuration mutation must be protected by the settings transaction lock")
                write = block.index(mutation)
                self.assertLess(min(lock_positions), write)
    def test_model_selection_and_removal_share_dashboard_lock(self):
        source = (Path(__file__).resolve().parents[1] / "webapp.py").read_text(encoding="utf-8")
        remove_start = source.index('if self.path == "/api/v1/models/remove":')
        remove_end = source.index('if self.path == "/api/v1/models/select":', remove_start)
        remove_block = source[remove_start:remove_end]
        self.assertLess(remove_block.index("with MODEL_DOWNLOAD_LOCK:"), remove_block.index("remove_downloaded_model("))
        self.assertLess(remove_block.index("with SETTINGS_LOCK:"), remove_block.index("remove_downloaded_model("))
        self.assertLess(remove_block.index("selected = current_model_selection()"), remove_block.index("remove_downloaded_model("))
        select_start = remove_end
        select_end = source.index('if self.path == "/api/v1/models/download":', select_start)
        select_block = source[select_start:select_end]
        self.assertLess(select_block.index("with SETTINGS_LOCK:"), select_block.index("result = save_model_selection("))
        self.assertLess(select_block.index("inspect_local_model("), select_block.index("result = save_model_selection("))
    def test_backup_restore_serializes_runtime_lifecycle_and_configuration(self):
        source = (Path(__file__).resolve().parents[1] / "webapp.py").read_text(encoding="utf-8")
        start = source.split('if self.path == "/api/v1/runtime/start":', 1)[1].split('if self.path == "/api/v1/runtime/stop":', 1)[0]
        self.assertLess(start.index("with RUNTIME_LOCK:"), start.index("runtime.start()"))
        stop = source.split('if self.path == "/api/v1/runtime/stop":', 1)[1].split("try:", 1)[0]
        self.assertLess(stop.index("with RUNTIME_LOCK:"), stop.index("runtime.stop()"))
        restore = source.split('if self.path == "/api/v1/backups/restore":', 1)[1].split('if self.path == "/api/v1/viewer-digests/item":', 1)[0]
        lifecycle_lock = restore.index("with RUNTIME_LOCK:")
        settings_lock = restore.index("with (SETTINGS_LOCK")
        restore_call = restore.index("restore_backup(DATA_DIR, payload[\"filename\"])")
        self.assertIn("Stop the companion runtime before restoring application data.", restore)
        self.assertNotIn("Stop the the companion runtime", restore)
        self.assertLess(lifecycle_lock, settings_lock)
        self.assertLess(settings_lock, restore_call)
        for lock in (
            "VIEWER_MEMORY_LOCK", "VIEWER_CONVERSATION_MEMORY_LOCK",
            "CHANNEL_CONVERSATION_MEMORY_LOCK", "CHARACTER_CONTINUITY_LOCK",
            "PROMPT_DRAFT_STORE_LOCK", "USAGE_ANALYTICS_LOCK", "BACKUP_SCHEDULE_LOCK",
        ):
            self.assertIn(lock, restore)
            self.assertLess(restore.index(f"with ({'SETTINGS_LOCK'}"), restore.index(lock))
        self.assertEqual(restore.count("with RUNTIME_LOCK:"), 1)
        self.assertEqual(restore.count("with (SETTINGS_LOCK"), 1)

    def test_setup_and_migration_mutations_share_restore_configuration_lock(self):
        source = (Path(__file__).resolve().parents[1] / "webapp.py").read_text(encoding="utf-8")
        migration = source.split('if self.path == "/api/v1/migrations/apply":', 1)[1].split('if self.path == "/api/v1/models/parameters":', 1)[0]
        self.assertLess(migration.index("with application_data_snapshot_lock():"), migration.index("apply_migrations(DATA_DIR"))
        post_start = source.index("def do_POST")
        setup_start = source.index('if self.path == "/api/v1/setup":', post_start)
        setup_end = source.index('if self.path == "/api/v1/profiles":', setup_start)
        setup = source[setup_start:setup_end]
        self.assertLess(setup.index("with application_data_snapshot_lock():"), setup.index("mark_setup_complete(DATA_DIR)"))
        self.assertLess(setup.index("with application_data_snapshot_lock():"), setup.index("reopen_setup(DATA_DIR)"))
    def test_only_allowlisted_settings_are_exposed(self):
        webapp.SETTINGS_FILE.write_text(
            '{"bot_login":"saint_prototype_nr5","stream_password":"secret","action_allowlist_json":"[]","unknown_secret":"hidden"}',
            encoding="utf-8",
        )
        self.assertEqual(webapp.safe_settings(), {
            "action_allowlist_json": "[]",
            "native_twitch_viewer_lookup_enabled": True,
        })

    def test_safe_settings_migrates_retired_personality_preset(self):
        webapp.SETTINGS_FILE.write_text(
            '{"personality_preset":"Johnny 5-inspired","bot_login":"saint_prototype_nr5"}',
            encoding="utf-8",
        )
        self.assertEqual(webapp.safe_settings()["personality_preset"], "Balanced companion")

    def test_valid_personality_settings_are_merged(self):
        merged = webapp.validate_settings({"personality_state": "angry", "personality_intensity": 88})
        self.assertEqual(merged["personality_state"], "angry")
        self.assertEqual(merged["personality_intensity"], 88)

    def test_twitch_command_prefix_setting_is_persistable_strict_and_classified(self):
        for prefix in ("!", "?", "!!", "$"):
            merged = webapp.validate_settings({"twitch_command_prefix": prefix}, current_settings={})
            self.assertEqual(merged["twitch_command_prefix"], prefix)
        for prefix in ("", "abcdefgh!", "help", "a?", "a b", "é", "\n"):
            with self.subTest(prefix=prefix):
                with self.assertRaises(ValueError):
                    webapp.validate_settings({"twitch_command_prefix": prefix}, current_settings={})
        inventory = {item["key"]: item for item in webapp.settings_inventory()}
        self.assertEqual(inventory["twitch_command_prefix"]["apply_mode"], "next_event")
        self.assertIn("saved punctuation prefix", inventory["twitch_command_prefix"]["apply_description"])
        self.assertEqual(inventory["twitch_command_prefix"]["category"], "Twitch integration")
        self.assertEqual(inventory["twitch_command_prefix"]["label"], "Twitch chat-command prefix")

    def test_twitch_command_prefix_dashboard_loads_and_saves_with_connection_editor(self):
        root = Path(__file__).resolve().parents[1] / "web"
        html = (root / "index.html").read_text(encoding="utf-8")
        app_js = (root / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn('id="twitch-command-prefix"', html)
        self.assertIn('maxlength="8"', html)
        self.assertIn('settings.twitch_command_prefix||"!"', app_js)
        self.assertIn('twitch_command_prefix:$("twitch-command-prefix").value.trim()', app_js)
        self.assertIn("Save native Twitch settings", html)

    def test_native_twitch_viewer_lookup_setting_is_persistable_and_strictly_boolean(self):
        merged = webapp.validate_settings({"native_twitch_viewer_lookup_enabled": True}, current_settings={})
        self.assertIs(merged["native_twitch_viewer_lookup_enabled"], True)
        with self.assertRaises(ValueError):
            webapp.validate_settings({"native_twitch_viewer_lookup_enabled": "true"}, current_settings={})
        with self.assertRaisesRegex(ValueError, "only supported viewer identity source"):
            webapp.validate_settings({"native_twitch_viewer_lookup_enabled": False}, current_settings={})
        inventory = {item["key"]: item for item in webapp.settings_inventory()}
        self.assertEqual(inventory["native_twitch_viewer_lookup_enabled"]["apply_mode"], "next_viewer_lookup")
        self.assertIn("sole viewer identity source", inventory["native_twitch_viewer_lookup_enabled"]["apply_description"])

    def test_saved_native_twitch_lookup_selection_is_visible_to_runtime_settings_provider(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with patch.object(webapp, "DATA_DIR", root), patch.object(webapp, "SETTINGS_FILE", root / "settings.json"):
                candidate = webapp.validate_settings(
                    {"native_twitch_viewer_lookup_enabled": True}, current_settings={}
                )
                webapp.atomic_save_settings(candidate)
                # The runtime is constructed with settings_provider=webapp.safe_settings.
                self.assertIs(webapp.safe_settings()["native_twitch_viewer_lookup_enabled"], True)

    def test_twitch_viewer_lookup_dashboard_exposes_mandatory_native_helix_source(self):
        root = Path(__file__).resolve().parents[1] / "web"
        html = (root / "index.html").read_text(encoding="utf-8")
        app_js = (root / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn('id="native-twitch-viewer-lookup-enabled"', html)
        self.assertIn('id="native-twitch-viewer-lookup-save"', html)
        self.assertIn('native_twitch_viewer_lookup_enabled', app_js)
        self.assertIn("always uses Twitch Helix", html)
        self.assertNotIn("Compatibility lookup requires", html)

    def test_offline_mode_setting_is_persistable_and_strictly_boolean(self):
        merged = webapp.validate_settings({"offline_mode": True})
        self.assertIs(merged["offline_mode"], True)
        with self.assertRaises(ValueError):
            webapp.validate_settings({"offline_mode": "true"})

    def test_system_tab_exposes_offline_test_mode_and_captured_output(self):
        html = (Path(__file__).resolve().parents[1] / "web" / "index.html").read_text(encoding="utf-8")
        self.assertIn('id="offline-mode"', html)
        self.assertIn('id="save-offline-mode"', html)
        self.assertIn('id="offline-output"', html)
        self.assertIn("sent to Twitch", html)

    def test_guarded_action_settings_are_allowlisted_but_secrets_are_not(self):
        with self.assertRaises(ValueError):
            webapp.validate_settings({"stream_password": "do-not-accept"})
        merged = webapp.validate_settings({
            "action_execution_enabled": False,
            "action_allowlist_json": '["safe-action-id"]',
            "action_cooldown_seconds": 60,
        })
        self.assertFalse(merged["action_execution_enabled"])
        self.assertEqual(json.loads(merged["action_allowlist_json"]), ["safe-action-id"])
        for payload in (
            {"action_allowlist_json": "[1]"},
            {"action_allowlist_json": '["same","same"]'},
            {"action_allowlist_json": '[""]'},
            {"action_cooldown_seconds": 0},
            {"action_cooldown_seconds": True},
        ):
            with self.subTest(payload=payload), self.assertRaises(ValueError):
                webapp.validate_settings(payload)

    def test_rejects_out_of_range_values_and_boolean_as_integer(self):
        for payload in (
            {"personality_intensity": 101},
            {"num_ctx": 999999},
            {"temperature": 3.0},
            {"top_k": True},
        ):
            with self.subTest(payload=payload), self.assertRaises(ValueError):
                webapp.validate_settings(payload)

    def test_native_twitch_subscription_and_output_settings_are_validated(self):
        merged = webapp.validate_settings({
            "stream_events_json": '{"twitch":["Follow"]}',
            "event_response_events_json": '{"Twitch":["Follow","Raid"]}',
            "inference_timeout": 45,
        })
        self.assertEqual(json.loads(merged["stream_events_json"]), {"Twitch": ["Follow"]})
        self.assertEqual(webapp.validate_settings({"stream_events_json": "{}"})["stream_events_json"], "{}")
        self.assertEqual(json.loads(merged["event_response_events_json"]), {"Twitch": ["Follow", "Raid"]})
        for payload in (
            {"stream_events_json": "[]"},
            {"stream_events_json": '{"Twitch":[""]}'},
            {"event_response_events_json": "[]"},
            {"event_response_events_json": '{"Twitch":["Follow","Follow"]}'},
            {"send_platform": "unknown"},
            {"inference_timeout": 121},
        ):
            with self.subTest(payload=payload), self.assertRaises(ValueError):
                webapp.validate_settings(payload)

    def test_stream_memory_and_reaction_settings_are_validated(self):
        merged = webapp.validate_settings({
            "stream_memory_enabled": True,
            "stream_memory_max_topics": 10,
            "context_messages": 12,
            "event_reactions_enabled": True,
            "proactive_enabled": False,
            "proactive_quiet_period_seconds": 600,
            "proactive_cooldown_seconds": 1200,
            "proactive_max_per_hour": 2,
        })
        self.assertTrue(merged["stream_memory_enabled"])
        self.assertTrue(merged["event_reactions_enabled"])
        with self.assertRaises(ValueError):
            webapp.validate_settings({"event_reaction_categories_json": '["community"]'})
        for payload in (
            {"stream_memory_max_topics": 0},
            {"context_messages": 201},
            {"proactive_quiet_period_seconds": 59},
            {"proactive_cooldown_seconds": 86401},
            {"proactive_max_per_hour": 13},
        ):
            with self.subTest(payload=payload), self.assertRaises(ValueError):
                webapp.validate_settings(payload)

    def test_viewer_memory_retention_setting_is_bounded_and_defaults_to_disabled(self):
        self.assertEqual(webapp.safe_settings().get("viewer_memory_retention_days", 0), 0)
        self.assertEqual(
            webapp.validate_settings({"viewer_memory_retention_days": 365})["viewer_memory_retention_days"],
            365,
        )
        for value in (-1, 3651, True):
            with self.subTest(value=value), self.assertRaises(ValueError):
                webapp.validate_settings({"viewer_memory_retention_days": value})

    def test_model_setting_can_be_cleared_to_use_first_loaded_model(self):
        merged = webapp.validate_settings({"model": ""})
        self.assertEqual(merged["model"], "")

    def test_event_deduplication_settings_are_validated(self):
        merged = webapp.validate_settings({"deduplicate_events": True, "event_dedup_window_seconds": 30})
        self.assertTrue(merged["deduplicate_events"])
        self.assertEqual(merged["event_dedup_window_seconds"], 30)
        for payload in ({"deduplicate_events": "yes"}, {"event_dedup_window_seconds": 0},
                        {"event_dedup_window_seconds": 3601}):
            with self.subTest(payload=payload), self.assertRaises(ValueError):
                webapp.validate_settings(payload)

    def test_native_runtime_settings_are_validated(self):
        merged = webapp.validate_settings({"twitch_broadcaster_user_id": "123456789", "stream_memory_enabled": True, "proactive_enabled": False, "num_ctx": 4096}, current_settings={})
        self.assertEqual(merged["twitch_broadcaster_user_id"], "123456789")
        self.assertTrue(merged["stream_memory_enabled"])
        for payload in ({"bot_login": "bad login"}, {"stream_url": "https://example.com"}, {"send_platform": "youtube"}, {"temperature": float("nan")}, {"top_p": float("inf")}):
            with self.subTest(payload=payload), self.assertRaises(ValueError):
                webapp.validate_settings(payload)

    def test_invalid_persisted_values_are_ignored_individually(self):
        webapp.SETTINGS_FILE.write_text(json.dumps({
            "bot_login": "saint_prototype_nr5",
            "temperature": 999,
            "top_k": True,
        }), encoding="utf-8")
        settings = webapp.safe_settings()
        self.assertNotIn("temperature", settings)
        self.assertNotIn("top_k", settings)

    def test_generated_token_is_written_with_newline_and_private_permissions(self):
        with tempfile.TemporaryDirectory() as directory:
            token_path = Path(directory) / "web-ui-token"
            with patch.object(webapp, "TOKEN_FILE", token_path), patch.dict(os.environ, {"WEB_UI_TOKEN": ""}):
                token = webapp.get_token()
            self.assertEqual(token_path.read_text(encoding="utf-8").strip(), token)
            self.assertEqual(token_path.stat().st_mode & 0o777, 0o600)

    def test_rotated_token_survives_backend_restart(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            token_path = root / "web-ui-token"
            with patch.object(webapp, "DATA_DIR", root), patch.object(webapp, "TOKEN_FILE", token_path), patch.dict(os.environ, {"WEB_UI_TOKEN": ""}):
                rotated = webapp.rotate_dashboard_token()
                self.assertEqual(token_path.read_text(encoding="utf-8").strip(), rotated)
                self.assertNotIn("\\\\n", token_path.read_text(encoding="utf-8"))
                # Simulate a fresh backend process loading the persisted token.
                self.assertEqual(webapp.get_token(), rotated)
                self.assertEqual(token_path.stat().st_mode & 0o777, 0o600)

    def test_blank_existing_token_fails_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            token_path = Path(directory) / "web-ui-token"
            token_path.write_text("\\n", encoding="utf-8")
            with patch.object(webapp, "TOKEN_FILE", token_path), patch.dict(os.environ, {"WEB_UI_TOKEN": ""}):
                with self.assertRaisesRegex(RuntimeError, "empty or too short"):
                    webapp.get_token()

    def test_corrupt_settings_cannot_be_overwritten_by_partial_update(self):
        original = "{not valid json"
        webapp.SETTINGS_FILE.write_text(original, encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "refusing to overwrite"):
            webapp.validate_settings({"personality_state": "angry"})
        self.assertEqual(webapp.SETTINGS_FILE.read_text(encoding="utf-8"), original)

    def test_non_object_settings_cannot_be_overwritten_by_partial_update(self):
        original = "[]"
        webapp.SETTINGS_FILE.write_text(original, encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "not a JSON object"):
            webapp.validate_settings({"personality_state": "sad"})
        self.assertEqual(webapp.SETTINGS_FILE.read_text(encoding="utf-8"), original)

    def test_atomic_save_round_trips_validated_settings(self):
        merged = webapp.validate_settings({"personality_preset": "Quiet observer"})
        webapp.atomic_save_settings(merged)
        self.assertEqual(webapp.read_settings()["personality_preset"], "Quiet observer")
        self.assertEqual(webapp.SETTINGS_FILE.stat().st_mode & 0o777, 0o600)


class WebModelDownloadValidationTests(unittest.TestCase):
    def test_download_rejects_browser_metadata_not_matching_hugging_face_catalogue(self):
        catalogue_entry = {
            "filename": "model-Q4_K_M.gguf",
            "path": "nested/model-Q4_K_M.gguf",
            "size": 1024,
            "sha256": "a" * 64,
            "revision": "abcdef1234567",
        }
        payload = {
            "repo_id": "owner/model",
            "path": catalogue_entry["path"],
            "revision": catalogue_entry["revision"],
            "size": catalogue_entry["size"] + 1,
            "sha256": catalogue_entry["sha256"],
        }
        details = {"access": "public"}
        with tempfile.TemporaryDirectory() as directory, \
             patch.object(webapp, "MODEL_DIR", Path(directory)), \
             patch.object(webapp, "get_model_details", return_value=details), \
             patch.object(webapp, "list_gguf_files", return_value=[catalogue_entry]) as list_files, \
             patch.object(webapp, "MODEL_DOWNLOAD_THREAD", None):
            with self.assertRaisesRegex(ValueError, "does not match the repository catalogue"):
                webapp.start_model_download(payload)
        list_files.assert_called_once_with("owner/model", details=details)

    def test_download_rejects_non_hex_sha256_before_starting_worker(self):
        payload = {
            "repo_id": "owner/model",
            "path": "model.gguf",
            "revision": "abcdef1234567",
            "size": 1024,
            "sha256": "z" * 64,
        }
        with self.assertRaisesRegex(ValueError, "64 hexadecimal characters"):
            webapp.start_model_download(payload)


class WebDownloadedModelSelectionTests(unittest.TestCase):
    def test_library_lists_only_regular_files_with_gguf_signature(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "nested").mkdir()
            (root / "nested" / "valid.gguf").write_bytes(b"GGUFmodel-data")
            (root / "invalid.gguf").write_bytes(b"not-a-gguf")
            (root / ".partial.gguf.part").write_bytes(b"GGUFpartial")
            (root / "link.gguf").symlink_to(root / "nested" / "valid.gguf")
            with patch.object(webapp, "MODEL_DIR", root):
                self.assertEqual(webapp.list_downloaded_models(), [{
                    "path": "nested/valid.gguf", "size": len(b"GGUFmodel-data"),
                }])

    def test_owner_can_select_and_clear_a_valid_downloaded_model(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            models = root / "models"
            data = root / "data"
            models.mkdir()
            (models / "Qwen3.5-9B-Q4_K_M.gguf").write_bytes(b"GGUFmodel-data")
            selection_file = data / "model-selection.json"
            with patch.object(webapp, "MODEL_DIR", models), \
                 patch.object(webapp, "DATA_DIR", data), \
                 patch.object(webapp, "MODEL_SELECTION_FILE", selection_file):
                result = webapp.save_model_selection({"path": "Qwen3.5-9B-Q4_K_M.gguf"})
                self.assertEqual(result["selection"], "Qwen3.5-9B-Q4_K_M.gguf")
                self.assertEqual(webapp.current_model_selection(), result["selection"])
                self.assertEqual(selection_file.stat().st_mode & 0o777, 0o600)
                self.assertEqual(webapp.save_model_selection({"path": ""}), {"selection": ""})
                self.assertEqual(webapp.current_model_selection(), "")

    def test_model_selection_rejects_invalid_files_and_path_traversal(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            models = root / "models"
            models.mkdir()
            (models / "bad.gguf").write_bytes(b"not-gguf")
            outside = root / "outside.gguf"
            outside.write_bytes(b"GGUFexternal")
            (models / "escape.gguf").symlink_to(outside)
            with patch.object(webapp, "MODEL_DIR", models), \
                 patch.object(webapp, "DATA_DIR", root / "data"), \
                 patch.object(webapp, "MODEL_SELECTION_FILE", root / "data" / "model-selection.json"):
                for path in ("bad.gguf", "escape.gguf", "../outside.gguf"):
                    with self.subTest(path=path), self.assertRaises(ValueError):
                        webapp.save_model_selection({"path": path})

    def test_completed_download_is_not_blocked_by_a_thread_still_unwinding(self):
        class StubThread:
            def __init__(self, *args, **kwargs):
                self.started = False
            def start(self):
                self.started = True

        previous_download = webapp.MODEL_DOWNLOAD
        try:
            state = {"status": "completed", "repo_id": "owner/model", "path": "model.gguf",
                     "downloaded": 4, "total": 4, "error": "", "result": "model.gguf"}
            details = {"id": "owner/model", "access": "public", "sha": "a" * 40}
            catalogue = [{"path": "nested folder/model file.gguf", "revision": "a" * 40,
                          "size": 123, "sha256": "b" * 64}]
            with patch.object(webapp, "MODEL_DOWNLOAD", state), \
                 patch.object(webapp, "MODEL_DOWNLOAD_THREAD", Mock(is_alive=lambda: True)), \
                 patch("webapp.get_model_details", return_value=details) as lookup, \
                 patch("webapp.list_gguf_files", return_value=catalogue) as list_files, \
                 patch("webapp.threading.Thread", StubThread):
                webapp.start_model_download_url({
                    "url": "https://huggingface.co/owner/model/resolve/main/nested%20folder/model%20file.gguf",
                })
                self.assertEqual(state["status"], "downloading")
                self.assertEqual(state["total"], 123)
                self.assertEqual(state["path"], "nested folder/model file.gguf")
                self.assertIsInstance(webapp.MODEL_DOWNLOAD_THREAD, StubThread)
                self.assertTrue(webapp.MODEL_DOWNLOAD_THREAD.started)
                lookup.assert_called_once_with("owner/model", revision="main")
                list_files.assert_called_once_with("owner/model", details=details)
        finally:
            webapp.MODEL_DOWNLOAD = previous_download


    def test_cancel_request_publishes_cancelling_state_until_worker_finishes(self):
        state = {"status": "downloading"}
        cancel_event = threading.Event()
        with patch.object(webapp, "MODEL_DOWNLOAD", state), \
             patch.object(webapp, "MODEL_DOWNLOAD_CANCEL", cancel_event):
            webapp.cancel_model_download()
            self.assertTrue(cancel_event.is_set())
            self.assertEqual(webapp.model_download_snapshot()["status"], "cancelling")
            with self.assertRaisesRegex(RuntimeError, "No model download"):
                webapp.cancel_model_download()

    def test_cancelling_download_blocks_new_starts_before_hub_lookup(self):
        state = {"status": "cancelling"}
        with patch.object(webapp, "MODEL_DOWNLOAD", state), \
             patch("webapp.get_model_details") as lookup:
            with self.assertRaisesRegex(RuntimeError, "cancelling"):
                webapp.start_model_download({})
            with self.assertRaisesRegex(RuntimeError, "cancelling"):
                webapp.start_model_download_url({"url": "not a URL"})
        lookup.assert_not_called()

    def test_cancellation_race_is_rechecked_after_hub_metadata_lookup(self):
        details = {"access": "public", "sha": "a" * 40}
        catalogue = [{
            "path": "nested/model.gguf", "revision": "a" * 40,
            "size": 100, "sha256": "b" * 64,
        }]
        for starter, payload in (
            (webapp.start_model_download, {
                "repo_id": "owner/model", "path": "nested/model.gguf",
                "revision": "a" * 40, "size": 100, "sha256": "b" * 64,
            }),
            (webapp.start_model_download_url, {
                "url": "https://huggingface.co/owner/model/resolve/main/nested/model.gguf",
            }),
        ):
            with self.subTest(starter=starter.__name__), tempfile.TemporaryDirectory() as directory:
                state = {"status": "idle"}
                def resolve(*args, **kwargs):
                    state["status"] = "cancelling"
                    return details
                with patch.object(webapp, "MODEL_DOWNLOAD", state), \
                     patch.object(webapp, "MODEL_DIR", Path(directory)), \
                     patch("webapp.get_model_details", side_effect=resolve), \
                     patch("webapp.list_gguf_files", return_value=catalogue):
                    with self.assertRaisesRegex(RuntimeError, "cancelling"):
                        starter(payload)


class WebModelServiceFailureTests(unittest.TestCase):
    def test_partial_download_listing_returns_disk_capacity(self):
        with tempfile.TemporaryDirectory() as directory:
            base = self._server()
            request = urllib.request.Request(
                base + "/api/v1/models/partials",
                headers={"Authorization": "Bearer " + webapp.TOKEN},
            )
            with patch.object(webapp, "MODEL_DIR", Path(directory)), \
                 patch("webapp.list_stale_partial_downloads", return_value=[]) as listing:
                with urllib.request.urlopen(request, timeout=2) as response:
                    payload = json.loads(response.read())
            self.assertEqual(payload["partials"], [])
            self.assertEqual(payload["retention_days"], 7)
            self.assertGreater(payload["disk"]["total_bytes"], 0)
            self.assertGreaterEqual(payload["disk"]["free_bytes"], 0)
            listing.assert_called_once_with(Path(directory))

    def _server(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), webapp.Handler)
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.addCleanup(worker.join, 2)
        return f"http://127.0.0.1:{server.server_port}"

    def test_model_search_returns_gateway_error_when_hugging_face_is_unavailable(self):
        base = self._server()
        request = urllib.request.Request(
            base + "/api/v1/models/search?q=gguf",
            headers={"Authorization": "Bearer " + webapp.TOKEN},
        )
        with patch("webapp.search_gguf_models", side_effect=webapp.requests.ConnectionError("upstream offline")):
            with self.assertRaises(urllib.error.HTTPError) as caught:
                urllib.request.urlopen(request, timeout=2)
        self.assertEqual(caught.exception.code, 502)
        self.assertEqual(
            json.loads(caught.exception.read()),
            {"error": "Hugging Face model service is temporarily unavailable."},
        )

    def test_model_details_returns_gateway_error_when_hugging_face_is_unavailable(self):
        base = self._server()
        request = urllib.request.Request(
            base + "/api/v1/models/details",
            data=json.dumps({"repo_id": "owner/model"}).encode("utf-8"),
            method="POST",
            headers={
                "Authorization": "Bearer " + webapp.TOKEN,
                "Content-Type": "application/json",
            },
        )
        with patch("webapp.get_model_details", side_effect=webapp.requests.Timeout("upstream timeout")):
            with self.assertRaises(urllib.error.HTTPError) as caught:
                urllib.request.urlopen(request, timeout=2)
        self.assertEqual(caught.exception.code, 502)
        self.assertEqual(
            json.loads(caught.exception.read()),
            {"error": "Hugging Face model service is temporarily unavailable."},
        )


class WebAccessModeTests(unittest.TestCase):
    def test_lan_mode_allows_private_and_loopback_clients_without_a_token(self):
        handler = object.__new__(webapp.Handler)
        with patch.object(webapp, "WEB_AUTH_MODE", "lan"):
            for address in ("192.168.10.25", "10.0.0.4", "127.0.0.1", "::1"):
                handler.client_address = (address, 12345)
                with self.subTest(address=address):
                    self.assertTrue(handler.authorized())

    def test_lan_mode_rejects_public_and_invalid_client_addresses(self):
        handler = object.__new__(webapp.Handler)
        with patch.object(webapp, "WEB_AUTH_MODE", "lan"):
            for address in ("8.8.8.8", "1.1.1.1", "not-an-ip"):
                handler.client_address = (address, 12345)
                with self.subTest(address=address):
                    self.assertFalse(handler.authorized())

    def test_token_mode_still_requires_the_exact_bearer_token(self):
        handler = object.__new__(webapp.Handler)
        handler.client_address = ("127.0.0.1", 12345)
        handler.headers = {"Authorization": "Bearer test-token-that-is-long-enough-123456"}
        with patch.object(webapp, "TOKEN", "test-token-that-is-long-enough-123456"), patch.object(webapp, "WEB_AUTH_MODE", "token"):
            self.assertTrue(handler.authorized())
            handler.headers = {"Authorization": "Bearer wrong"}
            self.assertFalse(handler.authorized())

    def test_mutation_origin_guard_rejects_cross_origin_and_allows_same_origin_or_cli(self):
        handler = object.__new__(webapp.Handler)
        handler.headers = {
            "Origin": "https://attacker.example",
            "Host": "127.0.0.1:8000",
            "Sec-Fetch-Site": "cross-site",
        }
        self.assertFalse(handler.mutation_origin_allowed())
        handler.headers = {
            "Origin": "http://127.0.0.1:8000",
            "Host": "127.0.0.1:8000",
            "Sec-Fetch-Site": "same-origin",
        }
        self.assertTrue(handler.mutation_origin_allowed())
        handler.headers = {
            "Origin": "https://127.0.0.1:8000",
            "Host": "127.0.0.1:8000",
            "Sec-Fetch-Site": "same-site",
        }
        self.assertFalse(handler.mutation_origin_allowed())
        handler.headers = {
            "Origin": "http://127.0.0.1:9999",
            "Host": "127.0.0.1",
            "Sec-Fetch-Site": "same-site",
        }
        self.assertFalse(handler.mutation_origin_allowed())
        handler.headers = {}
        self.assertTrue(handler.mutation_origin_allowed())

    def test_request_host_guard_accepts_local_addresses_and_rejects_public_domains(self):
        handler = object.__new__(webapp.Handler)
        for host, expected in (
            ("127.0.0.1:8000", True),
            ("192.168.1.20:8000", True),
            ("[::1]:8000", True),
            ("localhost:8000", True),
            ("attacker.example:8000", False),
            ("8.8.8.8:8000", False),
            ("127.0.0.1:99999", False),
            ("127.0.0.1:bad", False),
        ):
            handler.headers = {"Host": host}
            with self.subTest(host=host):
                self.assertEqual(handler.request_host_is_local(), expected)


class LlamaReadinessTests(unittest.TestCase):
    def test_reports_model_loading_when_health_endpoint_returns_503(self):
        health = Mock(status_code=503, text="Loading model")
        with patch("webapp.requests.get", return_value=health) as get:
            result = webapp.llama_check()
        self.assertEqual(result["state"], "loading")
        self.assertTrue(result["reachable"])
        self.assertFalse(result["connected"])
        self.assertEqual(result["detail"], "Loading model")
        get.assert_called_once_with("http://llama:8080/health", timeout=2)

    def test_reports_ready_only_after_health_and_models_endpoints_succeed(self):
        health = Mock(status_code=200, text="")
        models = Mock(status_code=200)
        models.json.return_value = {"data": [{"id": "Qwen3.5-9B-Q4_K_M.gguf"}]}
        with patch("webapp.requests.get", side_effect=[health, models]) as get:
            result = webapp.llama_check()
        self.assertEqual(result["state"], "ready")
        self.assertTrue(result["connected"])
        self.assertEqual(result["models"], ["Qwen3.5-9B-Q4_K_M.gguf"])
        self.assertIn("loaded and ready", result["detail"])
        self.assertEqual(get.call_count, 2)

    def test_reports_starting_when_llama_server_is_not_accepting_connections(self):
        with patch("webapp.requests.get", side_effect=webapp.requests.ConnectionError("refused")):
            result = webapp.llama_check()
        self.assertEqual(result["state"], "starting")
        self.assertFalse(result["connected"])
        self.assertIn("Waiting", result["detail"])

    def test_reports_degraded_when_model_inventory_json_exceeds_recursion_limit(self):
        health = Mock(status_code=200, text="")
        models = Mock(status_code=200)
        models.json.side_effect = RecursionError("maximum recursion depth exceeded")
        with patch("webapp.requests.get", side_effect=[health, models]):
            result = webapp.llama_check()
        self.assertEqual(result["state"], "degraded")
        self.assertTrue(result["reachable"])
        self.assertFalse(result["connected"])
        self.assertEqual(result["models"], [])
        self.assertIn("too deeply nested", result["detail"])

    def test_reports_degraded_when_health_is_ok_but_no_model_is_listed(self):
        health = Mock(status_code=200, text="")
        models = Mock(status_code=200)
        models.json.return_value = {"data": []}
        with patch("webapp.requests.get", side_effect=[health, models]):
            result = webapp.llama_check()
        self.assertEqual(result["state"], "degraded")
        self.assertFalse(result["connected"])


class WebHealthEndpointTests(unittest.TestCase):
    def test_healthz_is_public_minimal_liveness_only(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), webapp.Handler)
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{server.server_port}/healthz", timeout=2) as response:
                self.assertEqual(response.status, 200)
                self.assertEqual(response.headers.get("Cache-Control"), "no-store")
                self.assertEqual(response.read(), b'{"status": "ok"}')
        finally:
            server.shutdown()
            server.server_close()
            worker.join(timeout=2)

    def test_healthz_rejects_public_host_header(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), webapp.Handler)
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            request = urllib.request.Request(
                f"http://127.0.0.1:{server.server_port}/healthz",
                headers={"Host": "attacker.example"},
            )
            with self.assertRaises(urllib.error.HTTPError) as caught:
                urllib.request.urlopen(request, timeout=2)
            self.assertEqual(caught.exception.code, 421)
        finally:
            server.shutdown()
            server.server_close()
            worker.join(timeout=2)


class WebReadinessEndpointTests(unittest.TestCase):
    def _request_readiness(self, connected):
        server = ThreadingHTTPServer(("127.0.0.1", 0), webapp.Handler)
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        original = webapp.llama_check
        webapp.llama_check = lambda: {"connected": connected, "models": ["test-model"] if connected else []}
        try:
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{server.server_port}/readyz", timeout=2) as response:
                    return response.status, response.read()
            except urllib.error.HTTPError as response:
                return response.code, response.read()
        finally:
            webapp.llama_check = original
            server.shutdown()
            server.server_close()
            worker.join(timeout=2)

    def test_readyz_requires_llama_cpp(self):
        status, body = self._request_readiness(True)
        self.assertEqual(status, 200)
        self.assertEqual(body, b'{"status": "ready"}')

    def test_readyz_returns_unavailable_without_llama_cpp(self):
        status, body = self._request_readiness(False)
        self.assertEqual(status, 503)
        self.assertEqual(body, b'{"status": "not_ready"}')


class WebRuntimeControlTests(unittest.TestCase):
    def _server(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), webapp.Handler)
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.addCleanup(worker.join, 2)
        return f"http://127.0.0.1:{server.server_port}"

    def test_runtime_status_requires_authentication(self):
        base = self._server()
        with patch.object(webapp, "WEB_AUTH_MODE", "token"):
            with self.assertRaises(urllib.error.HTTPError) as caught:
                urllib.request.urlopen(base + "/api/v1/runtime", timeout=2)
        self.assertEqual(caught.exception.code, 401)

    def test_authenticated_event_stream_pushes_runtime_snapshots(self):
        base = self._server()
        runtime = Mock()
        runtime.snapshot.return_value = {
            "running": True, "connected": True, "stream_live": True,
            "chat_messages_seen": 4, "generation_active": True,
        }
        original = webapp.RUNTIME
        webapp.RUNTIME = runtime
        try:
            request = urllib.request.Request(
                base + "/api/v1/events",
                headers={"Authorization": "Bearer " + webapp.TOKEN},
            )
            with urllib.request.urlopen(request, timeout=2) as response:
                self.assertEqual(response.headers.get("Content-Type"), "text/event-stream; charset=utf-8")
                event_line = response.readline()
                self.assertEqual(event_line, b"event: snapshot\n")
                line = response.readline()
                self.assertTrue(line.startswith(b"data: "))
                payload = json.loads(line[len(b"data: "):])
                self.assertTrue(payload["runtime"]["generation_active"])
        finally:
            webapp.RUNTIME = original

    def test_authenticated_start_endpoint_starts_headless_runtime(self):
        base = self._server()
        runtime = Mock()
        runtime.snapshot.return_value = {"running": True, "connected": False}
        request = urllib.request.Request(
            base + "/api/v1/runtime/start",
            data=b"",
            method="POST",
            headers={"Authorization": "Bearer " + webapp.TOKEN},
        )
        with patch("webapp.get_runtime", return_value=runtime):
            with urllib.request.urlopen(request, timeout=2) as response:
                self.assertEqual(response.status, 202)
                self.assertTrue(json.loads(response.read())["started"])
        runtime.start.assert_called_once()

    def test_lan_mode_rejects_cross_site_bodyless_runtime_mutation(self):
        base = self._server()
        runtime = Mock()
        original = webapp.RUNTIME
        webapp.RUNTIME = runtime
        try:
            request = urllib.request.Request(
                base + "/api/v1/runtime/stop",
                data=b"",
                method="POST",
                headers={"Origin": "http://attacker.example", "Sec-Fetch-Site": "cross-site"},
            )
            with patch.object(webapp, "WEB_AUTH_MODE", "lan"):
                with self.assertRaises(urllib.error.HTTPError) as caught:
                    urllib.request.urlopen(request, timeout=2)
            self.assertEqual(caught.exception.code, 403)
            runtime.stop.assert_not_called()
        finally:
            webapp.RUNTIME = original

    def test_token_mode_rejects_unauthenticated_post_before_parsing_or_mutating(self):
        base = self._server()
        request = urllib.request.Request(
            base + "/api/v1/character/continuity/reset",
            data=b"not-json",
            method="POST",
            headers={"Content-Type": "application/json"},
        )
        with patch.object(webapp, "WEB_AUTH_MODE", "token"), \
             patch("webapp.save_character_continuity") as save:
            with self.assertRaises(urllib.error.HTTPError) as caught:
                urllib.request.urlopen(request, timeout=2)
        self.assertEqual(caught.exception.code, 401)
        self.assertEqual(json.loads(caught.exception.read()), {"error": "Authentication required"})
        save.assert_not_called()

    def test_token_mode_rejects_unauthenticated_delete_before_reading_viewer_state(self):
        base = self._server()
        request = urllib.request.Request(
            base + "/api/v1/viewers/12345",
            data=b"not-json",
            method="DELETE",
            headers={"Content-Type": "application/json"},
        )
        with patch.object(webapp, "WEB_AUTH_MODE", "token"), \
             patch("webapp.read_viewer_memory") as read_memory:
            with self.assertRaises(urllib.error.HTTPError) as caught:
                urllib.request.urlopen(request, timeout=2)
        self.assertEqual(caught.exception.code, 401)
        self.assertEqual(json.loads(caught.exception.read()), {"error": "Authentication required"})
        read_memory.assert_not_called()

    def test_authenticated_json_mutation_rejects_cross_origin_even_with_same_site_fetch_metadata(self):
        base = self._server()
        request = urllib.request.Request(
            base + "/api/v1/character/continuity/reset",
            data=b'{"expected_interests":[]}',
            method="POST",
            headers={
                "Authorization": "Bearer " + webapp.TOKEN,
                "Content-Type": "application/json; charset=utf-8",
                "Origin": "http://attacker.example",
                "Sec-Fetch-Site": "same-site",
            },
        )
        with patch("webapp.save_character_continuity") as save:
            with self.assertRaises(urllib.error.HTTPError) as caught:
                urllib.request.urlopen(request, timeout=2)
        self.assertEqual(caught.exception.code, 403)
        self.assertEqual(json.loads(caught.exception.read()), {"error": "Cross-origin mutation request rejected"})
        save.assert_not_called()

    def test_json_body_rejects_duplicate_content_length_headers(self):
        from email.message import Message
        from io import BytesIO

        handler = object.__new__(webapp.Handler)
        handler.headers = Message()
        handler.headers.add_header("Content-Length", "2")
        handler.headers.add_header("Content-Length", "2")
        handler.rfile = BytesIO(b"{}")
        with self.assertRaisesRegex(ValueError, "exactly one valid Content-Length"):
            webapp.Handler.read_json_body(handler)

    def test_json_body_rejects_comma_joined_content_length_values(self):
        from email.message import Message
        from io import BytesIO

        handler = object.__new__(webapp.Handler)
        handler.headers = Message()
        handler.headers["Content-Length"] = "2, 2"
        handler.rfile = BytesIO(b"{}")
        with self.assertRaisesRegex(ValueError, "exactly one valid Content-Length"):
            webapp.Handler.read_json_body(handler)

    def test_post_rejects_transfer_encoding_before_bodyless_runtime_mutation(self):
        base = self._server()
        runtime = Mock()
        request = urllib.request.Request(
            base + "/api/v1/runtime/start",
            data=b"",
            method="POST",
            headers={
                "Authorization": "Bearer " + webapp.TOKEN,
                "Transfer-Encoding": "chunked",
            },
        )
        with patch("webapp.get_runtime", return_value=runtime):
            with self.assertRaises(urllib.error.HTTPError) as caught:
                urllib.request.urlopen(request, timeout=2)
        self.assertEqual(caught.exception.code, 400)
        self.assertIn("Transfer-Encoding is not supported", caught.exception.read().decode("utf-8"))
        runtime.start.assert_not_called()

    def test_delete_rejects_transfer_encoding_before_reading_viewer_state(self):
        base = self._server()
        request = urllib.request.Request(
            base + "/api/v1/viewers/12345",
            data=b"{}",
            method="DELETE",
            headers={
                "Authorization": "Bearer " + webapp.TOKEN,
                "Content-Type": "application/json",
                "Transfer-Encoding": "chunked",
            },
        )
        with patch("webapp.read_viewer_memory") as read_memory:
            with self.assertRaises(urllib.error.HTTPError) as caught:
                urllib.request.urlopen(request, timeout=2)
        self.assertEqual(caught.exception.code, 400)
        self.assertIn("Transfer-Encoding is not supported", caught.exception.read().decode("utf-8"))
        read_memory.assert_not_called()

    def test_json_mutation_rejects_nonstandard_numeric_constants_before_mutation(self):
        base = self._server()
        request = urllib.request.Request(
            base + "/api/v1/character/continuity/reset",
            data=b'{"expected_interests":NaN}',
            method="POST",
            headers={
                "Authorization": "Bearer " + webapp.TOKEN,
                "Content-Type": "application/json",
            },
        )
        with patch("webapp.save_character_continuity") as save:
            with self.assertRaises(urllib.error.HTTPError) as caught:
                urllib.request.urlopen(request, timeout=2)
        self.assertEqual(caught.exception.code, 400)
        self.assertIn("Non-standard JSON numeric constant", caught.exception.read().decode())
        caught.exception.close()
        save.assert_not_called()

    def test_json_mutation_rejects_duplicate_object_keys_before_mutation(self):
        base = self._server()
        request = urllib.request.Request(
            base + "/api/v1/character/continuity/reset",
            data=b'{"expected_interests":[],"expected_interests":["spoofed"]}',
            method="POST",
            headers={
                "Authorization": "Bearer " + webapp.TOKEN,
                "Content-Type": "application/json",
            },
        )
        with patch("webapp.save_character_continuity") as save:
            with self.assertRaises(urllib.error.HTTPError) as caught:
                urllib.request.urlopen(request, timeout=2)
        self.assertEqual(caught.exception.code, 400)
        self.assertIn("Duplicate JSON object keys", caught.exception.read().decode())
        caught.exception.close()
        save.assert_not_called()

    def test_json_mutation_rejects_simple_text_plain_content_type(self):
        base = self._server()
        request = urllib.request.Request(
            base + "/api/v1/character/continuity/reset",
            data=b"{}",
            method="POST",
            headers={
                "Authorization": "Bearer " + webapp.TOKEN,
                "Content-Type": "text/plain",
            },
        )
        with patch("webapp.save_character_continuity") as save:
            with self.assertRaises(urllib.error.HTTPError) as caught:
                urllib.request.urlopen(request, timeout=2)
        self.assertEqual(caught.exception.code, 415)
        save.assert_not_called()

    def test_authenticated_stream_context_clear_endpoint_clears_and_audits_ephemeral_runtime_state(self):
        base = self._server()
        runtime = Mock()
        runtime.clear_stream_context.return_value = {}
        request = urllib.request.Request(
            base + "/api/v1/runtime/stream-context/clear",
            data=b"{}",
            method="POST",
            headers={"Authorization": "Bearer " + webapp.TOKEN, "Content-Type": "application/json"},
        )
        with tempfile.TemporaryDirectory() as directory:
            audit_path = Path(directory) / "audit.jsonl"
            with patch("webapp.RUNTIME", runtime), patch.object(webapp, "DATA_DIR", Path(directory)), patch.object(webapp, "AUDIT_FILE", audit_path):
                with urllib.request.urlopen(request, timeout=2) as response:
                    self.assertEqual(response.status, 200)
                    self.assertTrue(json.loads(response.read())["cleared"])
            runtime.clear_stream_context.assert_called_once_with()
            records = [json.loads(line) for line in audit_path.read_text(encoding="utf-8").splitlines()]
            self.assertEqual([record["event"] for record in records], ["stream_context_cleared"])

    def test_retired_external_action_execution_endpoint_is_not_registered(self):
        base = self._server()
        request = urllib.request.Request(
            base + "/api/v1/actions/execute",
            data=json.dumps({
                "action_id": "safe-action-id",
                "confirmation": "RUN safe-action-id",
            }).encode("utf-8"),
            method="POST",
            headers={
                "Authorization": "Bearer " + webapp.TOKEN,
                "Content-Type": "application/json",
            },
        )
        with self.assertRaises(urllib.error.HTTPError) as caught:
            urllib.request.urlopen(request, timeout=2)
        self.assertEqual(caught.exception.code, 404)

    def test_command_reply_resolves_username_over_twitch_and_records_same_rng_value(self):
        base = self._server()
        runtime = Mock()
        runtime.snapshot.return_value = {"running": True}
        runtime.resolve_twitch_user_id.return_value = "123456"
        runtime.generate_command_reply.return_value = "A silly reply"
        request = urllib.request.Request(
            base + "/api/v1/runtime/reply",
            data=json.dumps({
                "message": "their pp measures out at 18 cm long make a joke!",
                "viewer_name": "ExampleUser",
                "pp_measurement": 18,
                "command_type": "pp_rng_joke",
            }).encode("utf-8"),
            method="POST",
            headers={
                "Authorization": "Bearer " + webapp.TOKEN,
                "Content-Type": "application/json",
            },
        )
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with (
                patch.object(webapp, "RUNTIME", runtime),
                patch.object(webapp, "VIEWER_MEMORY_FILE", root / "viewer_memory.json"),
                patch.object(webapp, "DATA_DIR", root),
                patch.object(webapp, "append_audit_event"),
            ):
                with urllib.request.urlopen(request, timeout=2) as response:
                    self.assertEqual(json.loads(response.read())["reply"], "A silly reply")
                self.assertEqual(
                    webapp.read_viewer_memory()["123456"]["pp_measurements"],
                    [18],
                )
        runtime.resolve_twitch_user_id.assert_called_once_with("ExampleUser")
        runtime.generate_command_reply.assert_called_once_with(
            "their pp measures out at 18 cm long make a joke!",
            display="ExampleUser", viewer_id="123456",
            command_context={"type": "pp_rng_joke", "measurement": 18},
        )

    def test_legacy_pp_payload_without_command_type_still_bypasses_llm(self):
        base = self._server()
        runtime = Mock()
        runtime.snapshot.return_value = {"running": True}
        runtime.resolve_twitch_user_id.return_value = "123456"
        runtime.generate_command_reply.return_value = "A deterministic joke"
        request = urllib.request.Request(
            base + "/api/v1/runtime/reply",
            data=json.dumps({
                "message": "their pp measures out at 18 cm long make a joke!",
                "viewer_name": "ExampleUser",
                "pp_measurement": 18,
            }).encode("utf-8"),
            method="POST",
            headers={
                "Authorization": "Bearer " + webapp.TOKEN,
                "Content-Type": "application/json",
            },
        )
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with (
                patch.object(webapp, "RUNTIME", runtime),
                patch.object(webapp, "VIEWER_MEMORY_FILE", root / "viewer_memory.json"),
                patch.object(webapp, "DATA_DIR", root),
                patch.object(webapp, "append_audit_event"),
            ):
                with urllib.request.urlopen(request, timeout=2) as response:
                    self.assertEqual(json.loads(response.read())["reply"], "A deterministic joke")
        runtime.generate_command_reply.assert_called_once_with(
            "their pp measures out at 18 cm long make a joke!",
            display="ExampleUser", viewer_id="123456",
            command_context={"type": "pp_rng_joke", "measurement": 18},
        )

    def test_command_reply_still_sends_when_active_viewer_lookup_fails(self):
        base = self._server()
        runtime = Mock()
        runtime.snapshot.return_value = {"running": True}
        runtime.resolve_twitch_user_id.side_effect = LookupError(
            "Viewer is not in Twitch active-viewer list."
        )
        runtime.generate_command_reply.return_value = "A silly reply"
        request = urllib.request.Request(
            base + "/api/v1/runtime/reply",
            data=json.dumps({
                "message": "ExampleUser their pp measures out at 18 cm long make a joke!",
                "viewer_name": "ExampleUser",
                "pp_measurement": 18,
            }).encode("utf-8"),
            method="POST",
            headers={
                "Authorization": "Bearer " + webapp.TOKEN,
                "Content-Type": "application/json",
            },
        )
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with (
                patch.object(webapp, "RUNTIME", runtime),
                patch.object(webapp, "VIEWER_MEMORY_FILE", root / "viewer_memory.json"),
                patch.object(webapp, "DATA_DIR", root),
                patch.object(webapp, "append_audit_event"),
            ):
                with urllib.request.urlopen(request, timeout=2) as response:
                    self.assertEqual(response.status, 200)
                    self.assertEqual(json.loads(response.read())["reply"], "A silly reply")
                self.assertEqual(webapp.read_viewer_memory(), {})
        runtime.generate_command_reply.assert_called_once_with(
            "ExampleUser their pp measures out at 18 cm long make a joke!", display="ExampleUser",
            viewer_id=None, command_context={"type": "pp_rng_joke", "measurement": 18},
        )

    def test_command_reply_records_invoking_viewers_generated_stat_and_passes_viewer_id(self):
        base = self._server()
        runtime = Mock()
        runtime.snapshot.return_value = {"running": True}
        runtime.generate_command_reply.return_value = "A silly reply"
        request = urllib.request.Request(
            base + "/api/v1/runtime/reply",
            data=json.dumps({
                "message": "Viewer asks for a joke",
                "viewer_id": "123456",
                "pp_measurement": 18,
            }).encode("utf-8"),
            method="POST",
            headers={
                "Authorization": "Bearer " + webapp.TOKEN,
                "Content-Type": "application/json",
            },
        )
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            memory_file = root / "viewer_memory.json"
            with patch.object(webapp, "RUNTIME", runtime), \
                 patch.object(webapp, "VIEWER_MEMORY_FILE", memory_file), \
                 patch.object(webapp, "DATA_DIR", root), \
                 patch.object(webapp, "append_audit_event"):
                with urllib.request.urlopen(request, timeout=2) as response:
                    self.assertEqual(json.loads(response.read())["reply"], "A silly reply")
                self.assertEqual(
                    webapp.read_viewer_memory()["123456"]["pp_measurements"],
                    [18],
                )
        runtime.generate_command_reply.assert_called_once_with(
            "Viewer asks for a joke", display="Twitch command",
            viewer_id="123456", command_context={"type": "pp_rng_joke", "measurement": 18},
        )

    def test_offline_command_reply_does_not_persist_viewer_rng_stat(self):
        base = self._server()
        runtime = Mock()
        runtime.snapshot.return_value = {"running": True, "offline_mode": True}
        runtime.generate_command_reply.return_value = "A dry-run reply"
        request = urllib.request.Request(
            base + "/api/v1/runtime/reply",
            data=json.dumps({
                "message": "Viewer asks for a joke",
                "viewer_id": "123456",
                "pp_measurement": 18,
            }).encode("utf-8"),
            method="POST",
            headers={
                "Authorization": "Bearer " + webapp.TOKEN,
                "Content-Type": "application/json",
            },
        )
        with patch.object(webapp, "RUNTIME", runtime), \
             patch("webapp.record_pp_measurement") as record_measurement, \
             patch("webapp.append_audit_event"):
            with urllib.request.urlopen(request, timeout=2) as response:
                payload = json.loads(response.read())
            self.assertEqual(payload["reply"], "A dry-run reply")
            self.assertTrue(payload["offline_mode"])
        record_measurement.assert_not_called()
        runtime.generate_command_reply.assert_called_once_with(
            "Viewer asks for a joke", display="Streamer.bot command",
            viewer_id="123456", command_context={"type": "pp_rng_joke", "measurement": 18},
        )

    def test_authenticated_stop_endpoint_stops_existing_runtime(self):
        base = self._server()
        runtime = Mock()
        runtime.snapshot.return_value = {"running": False}
        original = webapp.RUNTIME
        webapp.RUNTIME = runtime
        try:
            request = urllib.request.Request(
                base + "/api/v1/runtime/stop",
                data=b"",
                method="POST",
                headers={"Authorization": "Bearer " + webapp.TOKEN},
            )
            with urllib.request.urlopen(request, timeout=2) as response:
                self.assertEqual(response.status, 200)
                self.assertTrue(json.loads(response.read())["stopped"])
            runtime.stop.assert_called_once()
        finally:
            webapp.RUNTIME = original


class WebPersonalityPreviewTests(unittest.TestCase):
    def test_preview_uses_loaded_local_model_and_shared_personality(self):
        with patch("webapp.llama_check", return_value={"models": ["nr5-local"]}), \
             patch("webapp.llama_chat_completion", return_value={"choices": [{"message": {"content": "Curious beep!"}}]}) as completion, \
             patch("webapp.llama_response_text", return_value="Curious beep!"):
            result = webapp.preview_personality({"message": "How do robots learn?"})
        self.assertEqual(result["preview"], "Curious beep!")
        self.assertEqual(result["model"], "nr5-local")
        self.assertIn("effective_prompt", result)
        self.assertIn("effective_settings", result)
        self.assertEqual(completion.call_args.args[0], webapp.LLAMA_URL)
        self.assertEqual(completion.call_args.args[1], "nr5-local")
        self.assertIn("Current personality state:", completion.call_args.args[2][0]["content"])
        self.assertEqual(completion.call_args.kwargs["timeout"], 90)

    def test_preview_uses_unsaved_overrides_without_persisting_them(self):
        overrides = {
            "personality_state": "playful",
            "personality_intensity": 42,
            "consent_prompts_enabled": True,
        }
        with patch("webapp.safe_settings", return_value={}), \
             patch("webapp.PersonalityEngine.build_character_prompt", return_value="preview system prompt") as prompt_builder, \
             patch("webapp.llama_check", return_value={"models": ["nr5-local"]}), \
             patch("webapp.llama_chat_completion", return_value={"choices": [{"message": {"content": "Preview"}}]}), \
             patch("webapp.llama_response_text", return_value="Preview"):
            result = webapp.preview_personality({"message": "Say hello.", "overrides": overrides})
        self.assertEqual(result["preview"], "Preview")
        self.assertEqual(prompt_builder.call_args.kwargs["configured_state"], "playful")
        self.assertEqual(prompt_builder.call_args.kwargs["intensity"], 42)
        self.assertIs(prompt_builder.call_args.kwargs["consent_prompts_enabled"], True)

    def test_preview_uses_configured_inference_timeout(self):
        with patch("webapp.safe_settings", return_value={"inference_timeout": 110}), \
             patch("webapp.llama_check", return_value={"models": ["nr5-local"]}), \
             patch("webapp.llama_chat_completion", return_value={"choices": [{"message": {"content": "Ready"}}]}) as completion, \
             patch("webapp.llama_response_text", return_value="Ready"):
            webapp.preview_personality({"message": "Say hello."})
        self.assertEqual(completion.call_args.kwargs["timeout"], 110)

    def test_preview_rejects_empty_or_unbounded_input(self):
        for payload in ({}, {"message": ""}, {"message": "x" * 501}):
            with self.subTest(payload=payload), self.assertRaises(ValueError):
                webapp.preview_personality(payload)


class WebViewerMemoryTests(unittest.TestCase):
    def _server(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), webapp.Handler)
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.addCleanup(worker.join, 2)
        return f"http://127.0.0.1:{server.server_port}"

    def test_owner_can_save_inspect_and_delete_viewer_notes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            memory_file = root / "viewer_memory.json"
            with patch.object(webapp, "VIEWER_MEMORY_FILE", memory_file), patch.object(webapp, "DATA_DIR", root):
                base = self._server()
                body = json.dumps({
                    "user_id": "123456",
                    "record": {"preferred_name": "Ada", "interests": ["robotics"]},
                    "expected_record": {
                        "preferred_name": "", "interests": [], "community_jokes": [],
                        "preferences": [], "relationship_context": [], "shared_moments": [],
                    },
                }).encode()
                save_request = urllib.request.Request(
                    base + "/api/v1/viewers",
                    data=body,
                    method="POST",
                    headers={"Authorization": "Bearer " + webapp.TOKEN, "Content-Type": "application/json"},
                )
                with urllib.request.urlopen(save_request, timeout=2) as response:
                    self.assertEqual(response.status, 200)
                    self.assertTrue(json.loads(response.read())["saved"])
                self.assertEqual(memory_file.stat().st_mode & 0o777, 0o600)
                get_request = urllib.request.Request(
                    base + "/api/v1/viewers",
                    headers={"Authorization": "Bearer " + webapp.TOKEN},
                )
                with urllib.request.urlopen(get_request, timeout=2) as response:
                    self.assertEqual(json.loads(response.read())["viewers"]["123456"]["preferred_name"], "Ada")
                delete_request = urllib.request.Request(
                    base + "/api/v1/viewers/123456",
                    method="DELETE",
                    headers={"Authorization": "Bearer " + webapp.TOKEN, "Content-Type": "application/json"},
                    data=json.dumps({"expected_record": {
                        "preferred_name": "Ada", "interests": ["robotics"], "community_jokes": [],
                        "preferences": [], "relationship_context": [], "shared_moments": [],
                    }}).encode(),
                )
                with urllib.request.urlopen(delete_request, timeout=2) as response:
                    self.assertTrue(json.loads(response.read())["deleted"])
                self.assertEqual(webapp.read_viewer_memory(), {})

    def test_owner_note_edit_preserves_automatic_command_measurement_history(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            memory_file = root / "viewer_memory.json"
            with patch.object(webapp, "VIEWER_MEMORY_FILE", memory_file), patch.object(webapp, "DATA_DIR", root):
                webapp.save_viewer_memory({
                    "123456": {
                        "pp_measurements": [17],
                        "relationship_context": ["long-time community regular"],
                        "shared_moments": ["helped test the bot"],
                    },
                })
                webapp.update_viewer_memory({
                    "user_id": "123456",
                    "record": {"preferred_name": "Viewer", "interests": ["robots"]},
                    "expected_record": {
                        "pp_measurements": [17],
                        "relationship_context": ["long-time community regular"],
                        "shared_moments": ["helped test the bot"],
                    },
                })
                saved = webapp.read_viewer_memory()["123456"]
                self.assertEqual(saved["pp_measurements"], [17])
                self.assertEqual(saved["relationship_context"], ["long-time community regular"])
                self.assertEqual(saved["shared_moments"], ["helped test the bot"])

    def test_dashboard_profile_save_preserves_and_reconciles_fact_provenance(self):
        from viewer_memory import merge_explicit_viewer_facts

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            memory_file = root / "viewer_memory.json"
            with patch.object(webapp, "VIEWER_MEMORY_FILE", memory_file), patch.object(webapp, "DATA_DIR", root):
                learned = merge_explicit_viewer_facts("{}", "123456", "I love astronomy.")
                webapp.save_viewer_memory(learned)
                webapp.update_viewer_memory({
                    "user_id": "123456",
                    "record": {
                        "preferred_name": "Ada",
                        "interests": ["astronomy", "robotics"],
                        "community_jokes": [],
                    },
                    "expected_record": {},
                })
                saved = webapp.read_viewer_memory()["123456"]
                self.assertIn("I love astronomy.", saved["fact_provenance"][0]["source_message"])
                self.assertEqual(saved["fact_provenance"][0]["status"], "superseded")
                active = [fact for fact in saved["fact_provenance"] if fact["status"] == "active"]
                self.assertEqual(
                    {(fact["field"], fact["value"], fact["origin"]) for fact in active},
                    {
                        ("preferred_name", "Ada", "owner"),
                        ("interests", "astronomy", "owner"),
                        ("interests", "robotics", "owner"),
                    },
                )
                self.assertEqual(saved["interests"], ["astronomy", "robotics"])

    def test_dashboard_profile_save_rejects_malformed_fields_without_attribute_error(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            memory_file = root / "viewer_memory.json"
            with patch.object(webapp, "VIEWER_MEMORY_FILE", memory_file), patch.object(webapp, "DATA_DIR", root):
                with self.assertRaisesRegex(ValueError, "preferred_name"):
                    webapp.update_viewer_memory({
                        "user_id": "123456",
                        "record": {"preferred_name": 123, "interests": []},
                        "expected_record": {},
                    })
                self.assertEqual(webapp.read_viewer_memory(), {})

    def test_command_records_only_last_five_generated_viewer_measurements(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            memory_file = root / "viewer_memory.json"
            with patch.object(webapp, "VIEWER_MEMORY_FILE", memory_file), patch.object(webapp, "DATA_DIR", root):
                for value in (2, 8, 14, 21, 29, 11):
                    webapp.record_pp_measurement("123456", value)
                record = webapp.read_viewer_memory()["123456"]
                self.assertEqual(record["pp_measurements"], [8, 14, 21, 29, 11])
                self.assertEqual(memory_file.stat().st_mode & 0o777, 0o600)
                with self.assertRaises(ValueError):
                    webapp.record_pp_measurement("not-a-twitch-id", 12)
                with self.assertRaises(ValueError):
                    webapp.record_pp_measurement("123456", 31)

    def test_audit_log_is_private_and_contains_only_minimized_metadata(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            audit_path = root / "audit.jsonl"
            with patch.object(webapp, "DATA_DIR", root), patch.object(webapp, "AUDIT_FILE", audit_path):
                webapp.append_audit_event("settings_updated", {"keys": ["bot_login", "temperature"]})
                webapp.append_audit_event("viewer_memory_saved", {"viewer_id_hash": "0123456789abcdef"})
                webapp.append_audit_event("stream_context_cleared")
                webapp.append_audit_event("viewer_pp_measurement_recorded", {"viewer_id_hash": "0123456789abcdef"})
                webapp.append_audit_event("character_continuity_saved", {"card_count": 1})
                webapp.append_audit_event("character_continuity_reset")
            self.assertEqual(audit_path.stat().st_mode & 0o777, 0o600)
            lines = [json.loads(line) for line in audit_path.read_text(encoding="utf-8").splitlines()]
            self.assertEqual(lines[0]["metadata"]["keys"], ["bot_login", "temperature"])
            self.assertEqual(
                [line["event"] for line in lines[3:]],
                ["viewer_pp_measurement_recorded", "character_continuity_saved", "character_continuity_reset"],
            )
            self.assertNotIn("secret", audit_path.read_text(encoding="utf-8"))

    def test_audit_log_rejects_symlink_without_modifying_target(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / "outside.txt"
            target.write_text("do not modify", encoding="utf-8")
            audit_path = root / "audit.jsonl"
            audit_path.symlink_to(target)
            with patch.object(webapp, "DATA_DIR", root), patch.object(webapp, "AUDIT_FILE", audit_path):
                with self.assertRaisesRegex(OSError, "non-regular audit log"):
                    webapp.append_audit_event("runtime_started")
            self.assertEqual(target.read_text(encoding="utf-8"), "do not modify")
            self.assertTrue(audit_path.is_symlink())

    def test_audit_log_rejects_non_regular_path(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            audit_path = root / "audit.jsonl"
            audit_path.mkdir()
            with patch.object(webapp, "DATA_DIR", root), patch.object(webapp, "AUDIT_FILE", audit_path):
                with self.assertRaisesRegex(OSError, "non-regular audit log"):
                    webapp.append_audit_event("runtime_started")
            self.assertTrue(audit_path.is_dir())

    def test_viewer_memory_api_rejects_sensitive_notes_and_non_numeric_ids(self):
        with self.assertRaises(ValueError):
            webapp.update_viewer_memory({
                "user_id": "viewer-login",
                "record": {"preferred_name": "Ada"},
            })
        with self.assertRaises(ValueError):
            webapp.update_viewer_memory({
                "user_id": "123456",
                "record": {"preferred_name": "ada@example.com"},
            })




def _open_json_response(request, *, timeout=3):
    """Decode an API response and retain bounded server diagnostics on HTTP errors."""
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.loads(response.read())
    except urllib.error.HTTPError as error:
        try:
            detail = error.read(4096).decode("utf-8", errors="replace")
        except OSError:
            detail = "<response body unavailable>"
        raise AssertionError(
            f"{request.full_url} returned HTTP {error.code}: {detail[:1000]}"
        ) from error


class WebBackupCentreTests(unittest.TestCase):
    def _server(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), webapp.Handler)
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.addCleanup(worker.join, 2)
        return f"http://127.0.0.1:{server.server_port}"

    def test_backup_inventory_requires_authentication(self):
        base = self._server()
        auth_mode = patch.object(webapp, "WEB_AUTH_MODE", "token")
        auth_mode.start()
        self.addCleanup(auth_mode.stop)
        with self.assertRaises(urllib.error.HTTPError) as caught:
            urllib.request.urlopen(base + "/api/v1/backups", timeout=2)
        self.assertEqual(caught.exception.code, 401)

    def test_owner_can_create_and_list_application_backup_without_runtime_changes(self):
        base = self._server()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "settings.json").write_text('{"temperature":0.7}', encoding="utf-8")
            request = urllib.request.Request(
                base + "/api/v1/backups",
                data=b"{}",
                method="POST",
                headers={
                    "Authorization": "Bearer " + webapp.TOKEN,
                    "Content-Type": "application/json",
                },
            )
            with patch.object(webapp, "DATA_DIR", root), patch.object(webapp, "append_audit_event"):
                with urllib.request.urlopen(request, timeout=3) as response:
                    self.assertEqual(response.status, 201)
                    created = json.loads(response.read())["backup"]
                listing = urllib.request.Request(
                    base + "/api/v1/backups",
                    headers={"Authorization": "Bearer " + webapp.TOKEN},
                )
                with urllib.request.urlopen(listing, timeout=3) as response:
                    backups = json.loads(response.read())["backups"]
            self.assertEqual(len(backups), 1)
            self.assertEqual(backups[0]["filename"], created["filename"])
            self.assertFalse(backups[0]["includes_models"])
            self.assertEqual(root.joinpath("backups", created["filename"]).stat().st_mode & 0o777, 0o600)


    def test_emergency_stop_requires_authentication_and_typed_confirmation(self):
        base = self._server()
        auth_mode = patch.object(webapp, "WEB_AUTH_MODE", "token")
        auth_mode.start()
        self.addCleanup(auth_mode.stop)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with patch.object(webapp, "DATA_DIR", root), patch.object(webapp, "append_audit_event"):
                with self.assertRaises(urllib.error.HTTPError) as caught:
                    urllib.request.urlopen(
                        urllib.request.Request(
                            base + "/api/v1/emergency-stop", data=b'{"enabled":true,"confirmation":"ENABLE EMERGENCY STOP","expected_enabled":false}',
                            method="POST", headers={"Content-Type": "application/json"},
                        ), timeout=2,
                    )
                self.assertEqual(caught.exception.code, 401)
                request = urllib.request.Request(
                    base + "/api/v1/emergency-stop",
                    data=b'{"enabled":true,"confirmation":"wrong","expected_enabled":false}',
                    method="POST",
                    headers={"Authorization": "Bearer " + webapp.TOKEN, "Content-Type": "application/json"},
                )
                with self.assertRaises(urllib.error.HTTPError) as caught:
                    urllib.request.urlopen(request, timeout=2)
                self.assertEqual(caught.exception.code, 403)
                request = urllib.request.Request(
                    base + "/api/v1/emergency-stop",
                    data=b'{"enabled":true,"confirmation":"ENABLE EMERGENCY STOP","expected_enabled":false}',
                    method="POST",
                    headers={"Authorization": "Bearer " + webapp.TOKEN, "Content-Type": "application/json"},
                )
                with urllib.request.urlopen(request, timeout=2) as response:
                    self.assertTrue(json.loads(response.read())["emergency_stop"]["enabled"])
                self.assertTrue((root / "emergency-stop.json").exists())

    def test_permissions_endpoint_reports_safe_outbound_scopes(self):
        base = self._server()
        with patch.object(webapp, "safe_settings", return_value={
            "chat_output_enabled": False, "send_platform": "twitch",
            "event_reactions_enabled": True, "event_response_events_json": '{"OBS":["SceneChanged"]}',
            "action_execution_enabled": True, "action_allowlist_json": '["safe-action"]',
            "proactive_enabled": False, "viewer_memory_enabled": True,
            "viewer_memory_retention_days": 30, "stream_memory_enabled": False,
        }), patch.object(webapp, "DATA_DIR", Path(tempfile.mkdtemp())):
            request = urllib.request.Request(
                base + "/api/v1/permissions",
                headers={"Authorization": "Bearer " + webapp.TOKEN},
            )
            with urllib.request.urlopen(request, timeout=2) as response:
                permissions = json.loads(response.read())["permissions"]
        self.assertFalse(permissions["chat_output"]["enabled"])
        self.assertEqual(permissions["event_reactions"]["selected_event_count"], 1)
        self.assertEqual(permissions["native_actions"]["allowlisted_action_count"], 1)


    def test_profile_apply_uses_model_aware_hardware_validation(self):
        source = (Path(__file__).resolve().parents[1] / "webapp.py").read_text(encoding="utf-8")
        apply_section = source.split('if action == "apply" and set(payload)', 1)[1].split('if action == "delete"', 1)[0]
        self.assertIn('validate_hardware_for_selected_model(profile["hardware"])', apply_section)
        self.assertNotIn('validate_hardware_settings(profile["hardware"], detect_hardware())', apply_section)

    def test_import_export_and_apply_profile_without_exposing_secrets(self):
        base = self._server()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "settings.json").write_text("{}", encoding="utf-8")
            with patch.object(webapp, "DATA_DIR", root), patch.object(webapp, "SETTINGS_FILE", root / "settings.json"), patch.object(webapp, "append_audit_event"), patch.object(webapp, "validate_hardware_for_selected_model", side_effect=lambda payload: {key: value for key, value in payload.items() if key in {"tuning_mode", "backend_mode", "cpu_threads", "gpu_layers", "context_size", "parallel"}}), patch.dict("os.environ", {"MODEL_FILE": ""}):
                imported = urllib.request.Request(
                    base + "/api/v1/profiles",
                    data=json.dumps({"action": "import", "profile": {
                        "name": "Quiet Stream", "settings": {"temperature": 0.4, "chat_output_enabled": False},
                    }}).encode(),
                    method="POST",
                    headers={"Authorization": "Bearer " + webapp.TOKEN, "Content-Type": "application/json"},
                )
                with urllib.request.urlopen(imported, timeout=3) as response:
                    profile = json.loads(response.read())["profile"]
                preview = urllib.request.Request(
                    base + "/api/v1/profiles",
                    data=json.dumps({"action": "preview", "profile_id": profile["id"]}).encode(),
                    method="POST",
                    headers={"Authorization": "Bearer " + webapp.TOKEN, "Content-Type": "application/json"},
                )
                preview_payload = _open_json_response(preview)
                summary = preview_payload["summary"]
                preview_request = urllib.request.Request(
                    base + "/api/v1/profiles",
                    data=json.dumps({"action": "preview", "profile_id": profile["id"]}).encode(),
                    method="POST",
                    headers={"Authorization": "Bearer " + webapp.TOKEN, "Content-Type": "application/json"},
                )
                preview = _open_json_response(preview_request)
                apply_request = urllib.request.Request(
                    base + "/api/v1/profiles",
                    data=json.dumps({
                        "action": "apply",
                        "profile_id": profile["id"],
                        "confirmation": "APPLY PROFILE " + profile["id"],
                        "base_fingerprint": preview["base_fingerprint"],
                        "profile_fingerprint": preview["profile_fingerprint"],
                    }).encode(),
                    method="POST",
                    headers={"Authorization": "Bearer " + webapp.TOKEN, "Content-Type": "application/json"},
                )
                with urllib.request.urlopen(apply_request, timeout=3) as response:
                    applied = json.loads(response.read())
                self.assertTrue(applied["applied"])
                self.assertIn("temperature", applied["summary"]["changed_keys"])
                self.assertFalse(json.loads((root / "settings.json").read_text())["chat_output_enabled"])
                self.assertEqual(json.loads((root / "active-profile.json").read_text())["profile_id"], profile["id"])


    def test_applying_profile_with_empty_model_overrides_clears_previous_overrides(self):
        base = self._server()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            from model_parameters import read_model_parameters, save_model_parameters
            save_model_parameters(root, "previous.gguf", {"temperature": 0.2})
            (root / "settings.json").write_text("{}", encoding="utf-8")
            with patch.object(webapp, "DATA_DIR", root), patch.object(webapp, "SETTINGS_FILE", root / "settings.json"), patch.object(webapp, "append_audit_event"), patch.object(webapp, "validate_hardware_for_selected_model", side_effect=lambda payload: {key: value for key, value in payload.items() if key in {"tuning_mode", "backend_mode", "cpu_threads", "gpu_layers", "context_size", "parallel"}}), patch.dict("os.environ", {"MODEL_FILE": ""}):
                imported = urllib.request.Request(
                    base + "/api/v1/profiles",
                    data=json.dumps({"action": "import", "profile": {
                        "name": "Clean Model Defaults",
                        "settings": {"temperature": 0.7},
                        "model_parameters": {},
                    }}).encode(),
                    method="POST",
                    headers={"Authorization": "Bearer " + webapp.TOKEN, "Content-Type": "application/json"},
                )
                with urllib.request.urlopen(imported, timeout=3) as response:
                    profile = json.loads(response.read())["profile"]
                preview_request = urllib.request.Request(
                    base + "/api/v1/profiles",
                    data=json.dumps({"action": "preview", "profile_id": profile["id"]}).encode(),
                    method="POST",
                    headers={"Authorization": "Bearer " + webapp.TOKEN, "Content-Type": "application/json"},
                )
                preview = _open_json_response(preview_request)
                apply_request = urllib.request.Request(
                    base + "/api/v1/profiles",
                    data=json.dumps({"action": "apply", "profile_id": profile["id"],
                                     "confirmation": "APPLY PROFILE " + profile["id"],
                                     "base_fingerprint": preview["base_fingerprint"],
                                     "profile_fingerprint": preview["profile_fingerprint"]}).encode(),
                    method="POST",
                    headers={"Authorization": "Bearer " + webapp.TOKEN, "Content-Type": "application/json"},
                )
                with urllib.request.urlopen(apply_request, timeout=3) as response:
                    self.assertTrue(json.loads(response.read())["applied"])
            self.assertEqual(read_model_parameters(root, "previous.gguf"), {})

    def test_config_export_excludes_connection_secrets_and_import_creates_checkpoint(self):
        base = self._server()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "settings.json").write_text('{"temperature":0.7,"chat_output_enabled":true,"proactive_enabled":false}', encoding="utf-8")
            from hardware_detection import save_hardware_settings
            save_hardware_settings(root, {
                "tuning_mode": "manual", "backend_mode": "cpu",
                "cpu_threads": 1, "gpu_layers": 0, "context_size": 4096, "parallel": 1,
            })
            with patch.object(webapp, "DATA_DIR", root), patch.object(webapp, "SETTINGS_FILE", root / "settings.json"), patch.object(webapp, "append_audit_event"), patch.object(webapp, "validate_hardware_for_selected_model", side_effect=lambda payload: {key: value for key, value in payload.items() if key in {"tuning_mode", "backend_mode", "cpu_threads", "gpu_layers", "context_size", "parallel"}}), patch.dict("os.environ", {"MODEL_FILE": ""}):
                export_request = urllib.request.Request(
                    base + "/api/v1/config/export",
                    headers={"Authorization": "Bearer " + webapp.TOKEN},
                )
                with urllib.request.urlopen(export_request, timeout=3) as response:
                    package = json.loads(response.read())
                self.assertNotIn("stream_url", package["settings"])
                self.assertIs(package["settings"]["consent_prompts_enabled"], False)
                package["settings"]["temperature"] = 0.4
                package["settings"]["proactive_enabled"] = True
                preview_request = urllib.request.Request(
                    base + "/api/v1/config/import",
                    data=json.dumps({"action": "preview", "package": package}).encode(),
                    method="POST",
                    headers={"Authorization": "Bearer " + webapp.TOKEN, "Content-Type": "application/json"},
                )
                preview = _open_json_response(preview_request)
                self.assertIn("temperature", preview["summary"]["changed_settings"])
                self.assertNotIn("proactive_enabled", preview["summary"]["changed_settings"])
                apply_request = urllib.request.Request(
                    base + "/api/v1/config/import",
                    data=json.dumps({"action": "apply", "package": package,
                                     "confirmation": "IMPORT CONFIGURATION",
                                     "base_fingerprint": preview["base_fingerprint"]}).encode(),
                    method="POST",
                    headers={"Authorization": "Bearer " + webapp.TOKEN, "Content-Type": "application/json"},
                )
                with urllib.request.urlopen(apply_request, timeout=3) as response:
                    applied = json.loads(response.read())
                self.assertTrue(applied["imported"])
                self.assertTrue((root / "backups" / applied["safety_checkpoint"]).exists())
                saved_settings = json.loads((root / "settings.json").read_text())
                self.assertEqual(saved_settings["temperature"], 0.4)
                self.assertIs(saved_settings["proactive_enabled"], False)


    def test_profile_export_rejects_tampered_model_parameters(self):
        base = self._server()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with patch.object(webapp, "DATA_DIR", root), patch.object(webapp, "SETTINGS_FILE", root / "settings.json"):
                imported = urllib.request.Request(
                    base + "/api/v1/profiles",
                    data=json.dumps({"action": "import", "profile": {
                        "name": "Export Validation", "settings": {"temperature": 0.4},
                    }}).encode(),
                    method="POST",
                    headers={"Authorization": "Bearer " + webapp.TOKEN, "Content-Type": "application/json"},
                )
                with urllib.request.urlopen(imported, timeout=3) as response:
                    profile = json.loads(response.read())["profile"]
                profile_path = root / "profiles" / (profile["id"] + ".json")
                stored = json.loads(profile_path.read_text(encoding="utf-8"))
                stored["model_parameters"] = {"model.gguf": {"unexpected_secret": "must-not-export"}}
                profile_path.write_text(json.dumps(stored), encoding="utf-8")
                export_request = urllib.request.Request(
                    base + "/api/v1/profiles",
                    data=json.dumps({"action": "export", "profile_id": profile["id"]}).encode(),
                    method="POST",
                    headers={"Authorization": "Bearer " + webapp.TOKEN, "Content-Type": "application/json"},
                )
                with self.assertRaises(urllib.error.HTTPError) as raised:
                    urllib.request.urlopen(export_request, timeout=3)
                self.assertEqual(raised.exception.code, 400)

    def test_complete_settings_inventory_and_atomic_bulk_update(self):
        base = self._server()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            settings_path = root / "settings.json"
            settings_path.write_text('{"temperature":0.7,"top_p":0.9}', encoding="utf-8")
            with patch.object(webapp, "DATA_DIR", root), patch.object(webapp, "SETTINGS_FILE", settings_path), patch.object(webapp, "append_audit_event"):
                inventory_request = urllib.request.Request(
                    base + "/api/v1/settings/inventory",
                    headers={"Authorization": "Bearer " + webapp.TOKEN},
                )
                with urllib.request.urlopen(inventory_request, timeout=3) as response:
                    inventory = json.loads(response.read())["settings"]
                self.assertEqual({item["key"] for item in inventory}, set(webapp.SAFE_SETTINGS))
                update = urllib.request.Request(
                    base + "/api/v1/settings/bulk",
                    data=json.dumps({"changes": {"temperature": 0.5}, "reset_keys": ["top_p"]}).encode(),
                    method="POST",
                    headers={"Authorization": "Bearer " + webapp.TOKEN, "Content-Type": "application/json"},
                )
                with urllib.request.urlopen(update, timeout=3) as response:
                    result = json.loads(response.read())
                saved = json.loads(settings_path.read_text())
                self.assertEqual(saved["temperature"], 0.5)
                self.assertNotIn("top_p", saved)
                self.assertEqual(result["reset_keys"], ["top_p"])


    def test_event_on_react_and_per_event_cooldowns_survive_settings_api_save_reload(self):
        base = self._server()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            settings_path = root / "settings.json"
            settings_path.write_text("{}", encoding="utf-8")
            payload = {
                "stream_events_json": '{"Twitch":["ChatMessage","StreamOnline","StreamOffline","UpcomingAd"]}',
                "event_response_events_json": '{"Twitch":["UpcomingAd"]}',
                "event_reaction_cooldowns_json": '{"Twitch":{"UpcomingAd":900}}',
                "event_reactions_enabled": True,
            }
            with patch.object(webapp, "DATA_DIR", root), \
                 patch.object(webapp, "SETTINGS_FILE", settings_path), \
                 patch.object(webapp, "append_audit_event"):
                update = urllib.request.Request(
                    base + "/api/v1/settings/bulk",
                    data=json.dumps({"changes": payload, "reset_keys": []}).encode(),
                    method="POST",
                    headers={"Authorization": "Bearer " + webapp.TOKEN, "Content-Type": "application/json"},
                )
                with urllib.request.urlopen(update, timeout=3) as response:
                    result = json.loads(response.read())
                self.assertEqual(set(result["changed_keys"]), set(payload))
                saved = json.loads(settings_path.read_text(encoding="utf-8"))
                self.assertEqual({key: saved[key] for key in payload}, payload)
                with patch.object(webapp, "DATA_DIR", root), patch.object(webapp, "SETTINGS_FILE", settings_path):
                    reloaded = webapp.safe_settings()
                self.assertEqual({key: reloaded[key] for key in payload}, payload)
                cooldown_info = webapp.settings_inventory()
                cooldown_item = next(item for item in cooldown_info if item["key"] == "event_reaction_cooldowns_json")
                self.assertEqual(cooldown_item["apply_mode"], "next_event")


    def test_settings_inventory_explains_apply_timing_for_each_setting(self):
        inventory = {item["key"]: item for item in webapp.settings_inventory()}
        self.assertEqual(set(inventory), set(webapp.SAFE_SETTINGS))
        self.assertNotIn("stream_url", inventory)
        self.assertEqual(inventory["twitch_broadcaster_user_id"]["apply_mode"], "runtime_restart")
        self.assertEqual(inventory["temperature"]["apply_mode"], "next_inference")
        self.assertEqual(inventory["event_response_events_json"]["apply_mode"], "next_event")
        self.assertEqual(inventory["event_reaction_cooldowns_json"]["apply_mode"], "next_event")
        self.assertEqual(inventory["num_ctx"]["apply_mode"], "model_suitability")
        self.assertFalse(inventory["num_ctx"]["restart_required"])
        self.assertTrue(all(item["apply_description"] for item in inventory.values()))


    def test_configuration_overview_reports_profile_restart_hardware_and_model_overrides(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(webapp, "DATA_DIR", Path(directory)), \
                 patch.object(webapp, "safe_settings", return_value={"temperature": 0.7, "twitch_broadcaster_user_id": "123456789", "stream_events_json": "{}"}), \
                 patch.object(webapp, "list_profiles", return_value=[{"id": "abc123abc123", "name": "Quiet Stream", "active": True}]), \
                 patch.object(webapp, "hardware_dashboard_snapshot", return_value={
                     "desired": {"context_size": 8192}, "applied": {"context_size": 4096},
                     "restart_required": True, "selected_model": {
                         "filename": "sample.gguf", "effective_context": 4096, "context_length": 8192,
                     },
                 }), \
                 patch.object(webapp, "apply_model_parameters", return_value={
                     "temperature": 0.5,
                 }):
                result = webapp.configuration_overview()
        self.assertEqual(result["active_configuration"], "Quiet Stream")
        self.assertEqual(result["restart_dependent_settings"], ["twitch_broadcaster_user_id"])
        self.assertTrue(result["hardware"]["restart_required"])
        self.assertEqual(result["selected_model"]["name"], "sample.gguf")
        self.assertEqual(result["model_effective_overrides"]["temperature"], {"global": 0.7, "effective": 0.5})


    def test_settings_compatibility_warnings_explain_conflicting_and_suppressed_controls(self):
        warnings = webapp.settings_compatibility_warnings({
            "num_ctx": 2048,
            "num_predict": 4096,
            "context_messages": 0,
            "event_reactions_enabled": True,
            "event_response_events_json": "{}",
            "proactive_enabled": True,
            "proactive_max_per_hour": 0,
            "action_execution_enabled": True,
            "action_allowlist_json": "[]",
            "viewer_memory_enabled": True,
            "viewer_memory_retention_days": 0,
            "offline_mode": True,
            "chat_output_enabled": True,
        })
        codes = {item["code"] for item in warnings}
        self.assertTrue({
            "output_exceeds_context", "no_recent_chat_context",
            "event_reactions_without_selection", "proactive_zero_hourly_limit",
            "actions_without_allowlist", "viewer_memory_no_time_expiry",
            "offline_mode_suppresses_outbound",
        }.issubset(codes))
        self.assertEqual(next(item for item in warnings if item["code"] == "offline_mode_suppresses_outbound")["severity"], "info")

    def test_settings_compatibility_uses_applied_hardware_context_over_legacy_num_ctx(self):
        warnings = webapp.settings_compatibility_warnings(
            {"num_ctx": 8192, "num_predict": 5000},
            {"applied": {"context_size": 4096}, "desired": {"context_size": 8192}},
        )
        self.assertIn("output_exceeds_context", {item["code"] for item in warnings})


    def test_settings_compatibility_uses_selected_model_effective_context(self):
        warnings = webapp.settings_compatibility_warnings(
            {"num_ctx": 8192, "num_predict": 3000},
            {
                "applied": {"context_size": 8192},
                "desired": {"context_size": 8192},
                "selected_model": {"effective_context": 2048},
            },
        )
        self.assertIn("output_exceeds_context", {item["code"] for item in warnings})


    def test_per_event_reaction_guidance_is_validated_and_persisted_as_a_setting(self):
        guidance = '{"Twitch":{"Follow":"Welcome them warmly."}}'
        result = webapp.validate_settings({"event_reaction_guidance_json": guidance}, current_settings={})
        self.assertEqual(result["event_reaction_guidance_json"], guidance)
        with self.assertRaises(ValueError):
            webapp.validate_settings({"event_reaction_guidance_json": "not-json"}, current_settings={})
        with self.assertRaises(ValueError):
            webapp.validate_settings({"event_reaction_guidance_json": '{"Twitch":{"Follow":"' + ("x" * 501) + '"}}'}, current_settings={})
        inventory = {item["key"]: item for item in webapp.settings_inventory()}
        self.assertIn("event_reaction_guidance_json", inventory)
        self.assertEqual(inventory["event_reaction_guidance_json"]["apply_mode"], "next_event")

    def test_settings_compatibility_detects_selected_events_missing_from_subscriptions(self):
        warnings = webapp.settings_compatibility_warnings({
            "event_reactions_enabled": True,
            "event_response_events_json": '{"Twitch":["Follow"]}',
            "stream_events_json": '{"Twitch":["ChatMessage","StreamOnline","StreamOffline"]}',
        })
        warning = next(item for item in warnings if item["code"] == "selected_events_not_subscribed")
        self.assertIn("Twitch/Follow", warning["message"])


class CommandRedeemSubscriptionRefreshTests(unittest.TestCase):
    def test_profile_mutation_refresh_is_requested_when_runtime_is_connected(self):
        runtime = Mock()
        runtime.connected.is_set.return_value = True
        with patch.object(webapp, "RUNTIME", runtime):
            self.assertTrue(webapp.request_command_subscription_reconciliation())
        runtime.refresh_capabilities.assert_called_once_with()

    def test_profile_mutation_refresh_is_deferred_when_runtime_is_stopped(self):
        runtime = Mock()
        runtime.connected.is_set.return_value = False
        with patch.object(webapp, "RUNTIME", runtime):
            self.assertFalse(webapp.request_command_subscription_reconciliation())
        runtime.refresh_capabilities.assert_not_called()

    def test_profile_mutation_refresh_is_deferred_when_runtime_does_not_exist(self):
        with patch.object(webapp, "RUNTIME", None):
            self.assertFalse(webapp.request_command_subscription_reconciliation())


class CommandRedeemEditorContractTests(unittest.TestCase):
    def test_editor_exposes_local_profile_delete_without_provider_mutation(self):
        root = Path(__file__).resolve().parents[1]
        html = (root / "web" / "index.html").read_text(encoding="utf-8")
        script = (root / "web" / "assets" / "js" / "commands-redeems.js").read_text(encoding="utf-8")
        self.assertIn('id="commands-redeems-delete"', html)
        self.assertIn('/api/v1/commands-redeems/profile/delete', script)
        self.assertIn('Twitch commands and rewards are managed separately.', script)
        self.assertIn('Delete only this local response profile?', script)
        self.assertIn('expected_revision:revision', script)
        self.assertIn('selected=null', script)

    def test_unsaved_profiles_do_not_offer_delete(self):
        script = (Path(__file__).resolve().parents[1] / "web" / "assets" / "js" / "commands-redeems.js").read_text(encoding="utf-8")
        self.assertIn('hidden=!existing', script)
        self.assertIn('if(!profile){status("This profile has not been saved yet.");return;}', script)




class TwitchRewardMutationAuditTests(unittest.TestCase):
    def test_audit_failure_does_not_turn_confirmed_twitch_mutation_into_api_failure(self):
        with patch.object(webapp, "append_audit_event", side_effect=OSError("disk unavailable")):
            with self.assertLogs(webapp.LOG, level="ERROR"):
                self.assertFalse(webapp._append_twitch_reward_audit_event("create", "reward-123"))

    def test_successful_audit_records_exact_reward_mutation(self):
        with patch.object(webapp, "append_audit_event") as append:
            self.assertTrue(webapp._append_twitch_reward_audit_event("delete", "reward-456"))
        append.assert_called_once_with("twitch_custom_reward_deleted", {"reward_id": "reward-456"})

    def test_reward_manager_surfaces_audit_warning_after_confirmed_mutation(self):
        script = (Path(webapp.__file__).parent / "web" / "assets" / "js" / "commands-redeems.js").read_text(encoding="utf-8")
        self.assertIn('result.audit_recorded===false?" Twitch confirmed the change, but the local audit log could not be recorded."', script)
        self.assertIn('result.audit_recorded===false?" Twitch confirmed deletion, but the local audit log could not be recorded."', script)

    def test_reward_api_returns_confirmed_result_and_audit_health_separately(self):
        source = (Path(webapp.__file__).parent / "webapp.py").read_text(encoding="utf-8")
        route = source[source.index('if self.path == "/api/v1/commands-redeems/rewards":'):
                        source.index('if self.path == "/api/v1/commands-redeems/redemptions":')]
        self.assertIn('audit_recorded = _append_twitch_reward_audit_event(action, result["id"])', route)
        self.assertIn('"audit_recorded": audit_recorded', route)
        self.assertIn('self.send_json(200, {', route)



class TwitchRedemptionMutationAuditTests(unittest.TestCase):
    def test_audit_failure_does_not_obscure_confirmed_redemption_operation(self):
        with patch.object(webapp, "append_audit_event", side_effect=OSError("disk unavailable")):
            with self.assertLogs(webapp.LOG, level="ERROR"):
                self.assertFalse(webapp._append_twitch_redemption_audit_event(
                    "twitch_reward_redemption_status_updated", {"status": "FULFILLED"}))

    def test_successful_redemption_audit_records_operation_metadata(self):
        metadata = {"reward_id": "reward-123", "redemption_id": "redemption-456",
                    "status": "FULFILLED", "confirmed": True}
        with patch.object(webapp, "append_audit_event") as append:
            self.assertTrue(webapp._append_twitch_redemption_audit_event(
                "twitch_reward_redemption_recovery_checked", metadata))
        append.assert_called_once_with("twitch_reward_redemption_recovery_checked", metadata)

    def test_redemption_api_separates_provider_confirmation_from_audit_health(self):
        source = (Path(webapp.__file__).parent / "webapp.py").read_text(encoding="utf-8")
        route = source[source.index('if self.path == "/api/v1/commands-redeems/redemptions":'):
                        source.index('if self.path == "/api/v1/commands-redeems/profile/save":')]
        self.assertIn('_append_twitch_redemption_audit_event(', route)
        self.assertGreaterEqual(route.count('"audit_recorded": audit_recorded'), 3)

    def test_redemption_dashboard_surfaces_audit_failure_after_confirmation(self):
        script = (Path(webapp.__file__).parent / "web" / "assets" / "js" / "commands-redeems.js").read_text(encoding="utf-8")
        self.assertIn('updateResult.audit_recorded===false', script)
        self.assertIn('recovered.audit_recorded===false', script)
        self.assertIn('auditWarnings+" confirmed operation(s) could not be written to the local audit log."', script)


class NativeTwitchEventSubRetryApiContractTests(unittest.TestCase):
    def test_overflow_recovery_route_maps_invalid_adapter_summary_to_service_unavailable(self):
        source = (Path(webapp.__file__).parent / "webapp.py").read_text(encoding="utf-8")
        route = source[source.index('if self.path == "/api/v1/twitch/eventsub/recover-overflowed-redemptions":'):
                        source.index('if self.path == "/api/v1/twitch/eventsub/retry-deliveries":')]
        self.assertIn('"invalid_retry_state"', route)
        self.assertIn('self.send_json(503,', route)

    def test_eventsub_retry_routes_map_adapter_failure_to_service_unavailable(self):
        source = (Path(webapp.__file__).parent / "webapp.py").read_text(encoding="utf-8")
        delivery_route = source[source.index('if self.path == "/api/v1/twitch/eventsub/retry-deliveries":'):
                                source.index('if self.path == "/api/v1/twitch/eventsub/retry":')]
        optional_route = source[source.index('if self.path == "/api/v1/twitch/eventsub/retry":'):
                                source.index('if self.path == "/api/v1/twitch/oauth/disconnect"')]
        self.assertIn('"recovery_unavailable", "recovery_failed", "invalid_retry_state"', delivery_route)
        self.assertIn('"recovery_failed", "clock_unavailable"', optional_route)
        self.assertIn('self.send_json(503,', delivery_route)
        self.assertIn('self.send_json(503,', optional_route)

    def test_retry_api_does_not_report_noop_optional_recovery_as_success(self):
        source = (Path(webapp.__file__).parent / "webapp.py").read_text(encoding="utf-8")
        route = source[source.index('if self.path == "/api/v1/twitch/eventsub/retry":'):
                        source.index('if self.path in {"/api/v1/twitch/oauth/disconnect"')]
        self.assertIn('result.get("reason") == "no_unavailable_matching_subscriptions"', route)
        self.assertIn('"No matching unavailable EventSub subscriptions need recovery."', route)
        self.assertIn('self.send_json(409, {', route)
        self.assertIn('"clock_unavailable", "invalid_retry_state"', route)

    def test_retry_api_reports_inapplicable_required_chat_recovery_as_conflict(self):
        source = (Path(webapp.__file__).parent / "webapp.py").read_text(encoding="utf-8")
        route = source[source.index('if self.path == "/api/v1/twitch/eventsub/retry":'):
                        source.index('if self.path in {"/api/v1/twitch/oauth/disconnect"')]
        self.assertIn('result.get("reason") in {"session_not_active", "session_not_ready", "session_changed"}', route)
        self.assertIn('result.get("reason") in {"required_chat_recovery_in_progress", "required_chat_recovery_already_scheduled"}', route)
        self.assertIn('result.get("reason") == "required_chat_not_unavailable"', route)
        self.assertIn('self.send_json(409, {"error": "Required chat recovery', route)
        self.assertIn('result.get("reason") == "recovery_unavailable"', route)
        self.assertIn('self.send_json(503, {"error": "Native Twitch EventSub recovery is unavailable."', route)
        self.assertIn('"twitch_eventsub_required_chat_retry_scheduled"', route)
        self.assertIn('"twitch_eventsub_optional_retry_scheduled"', route)
        self.assertIn('if required_chat else "twitch_eventsub_optional_retry_scheduled"', route)


class NativeCommandRedeemWorkspaceIntegrationTests(unittest.TestCase):
    def test_workspace_exposes_native_reward_discovery_and_builtin_preview(self):
        source = (Path(webapp.__file__).parent / "webapp.py").read_text(encoding="utf-8")
        adapter = (Path(webapp.__file__).parent / "twitch_provider_adapter.py").read_text(encoding="utf-8")
        script = (Path(webapp.__file__).parent / "web" / "assets" / "js" / "commands-redeems.js").read_text(encoding="utf-8")
        html = (Path(webapp.__file__).parent / "web" / "index.html").read_text(encoding="utf-8")
        self.assertIn('reward_loader = getattr(native_adapter, "list_custom_rewards", None)', source)
        self.assertIn('profile["handler"] == "greet_user"', source)
        self.assertIn('profile["handler"] == "random_roll"', source)
        self.assertIn("channel_points/custom_rewards", adapter)
        self.assertIn("redeems=data.discovery?.redeems||[]", script)
        self.assertIn("...redeems.map(item=>", script)
        self.assertIn('handler:$("commands-redeems-mode").value==="built_in"', script)
        self.assertIn('commands-redeems-handler', html)
        self.assertIn('id="commands-redeems-per-user-cooldown"', html)
        self.assertIn('id="commands-redeems-rate-limit"', html)
        self.assertIn('per_user_cooldown_seconds:Number($("commands-redeems-per-user-cooldown").value)', script)
        self.assertIn('nativeBroadcasterId+":command:"+slug', script)

    def test_reward_discovery_never_enables_profiles(self):
        source = (Path(webapp.__file__).parent / "web" / "assets" / "js" / "commands-redeems.js").read_text(encoding="utf-8")
        self.assertIn('enabled:false,mode:"observe_only"', source)
        self.assertIn('New profiles remain disabled until you explicitly enable them.', source)


class NativeActionManualExecutionApiTests(unittest.TestCase):
    def test_manual_execution_uses_runtime_safety_interlocks_and_accepts_only_action_id(self):
        source = (Path(__file__).resolve().parents[1] / "webapp.py").read_text(encoding="utf-8")
        self.assertIn('if self.path == "/api/v1/actions/native/execute":', source)
        self.assertIn('set(payload) != {"action_id"}', source)
        self.assertIn('runtime.submit_native_action(action_id)', source)
        self.assertIn('self.send_json(202, {"queued": True, "job_id": job_id})', source)
        self.assertIn('native_action_execution_queued', source)
        self.assertIn('runtime.native_action_service.snapshot()', source)

class NativeActionQueueApiTests(unittest.TestCase):
    def test_queue_snapshot_is_authenticated(self):
        source = (Path(__file__).resolve().parents[1] / "webapp.py").read_text(encoding="utf-8")
        self.assertIn('urlsplit(self.path).path == "/api/v1/actions/queues"', source)
        self.assertIn('snapshot(include_completed=include_completed)', source)
        self.assertIn('include_completed_values[0] not in {"true", "false"}', source)
        self.assertLess(source.index("if not self.authorized()"), source.index('urlsplit(self.path).path == "/api/v1/actions/queues"'))

    def test_completed_execution_outcomes_are_opt_in_and_dashboard_consumes_them(self):
        root = Path(__file__).resolve().parents[1]
        service = (root / "action_service.py").read_text(encoding="utf-8")
        script = (root / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn("scheduler.snapshot(include_completed=include_completed)", service)
        self.assertIn('api("/api/v1/actions/queues?include_completed=true")', script)
        self.assertIn('textContent="Recent outcomes"', script)
        self.assertIn('textContent="Sub-action detail: "+job.progress.error', script)
        self.assertIn('"Last sub-action: "+(job.progress.step_name||job.progress.step_type||"Unknown")', script)
        self.assertIn('"completed","failed","cancelled","timed_out","unsupported","not_enabled"', script)

    def test_queue_mutations_require_authentication_and_same_origin(self):
        source = (Path(__file__).resolve().parents[1] / "webapp.py").read_text(encoding="utf-8")
        self.assertIn('"/api/v1/actions/queues/pause"', source)
        self.assertIn('"/api/v1/actions/queues/resume"', source)
        self.assertIn('"/api/v1/actions/pending/cancel"', source)
        self.assertIn("if not self.mutation_origin_allowed():", source)
        self.assertIn('runtime.native_action_service.cancel(payload["job_id"])', source)

    def test_queue_and_pending_panels_are_wired_to_authenticated_api(self):
        root = Path(__file__).resolve().parents[1]
        html = (root / "web" / "index.html").read_text(encoding="utf-8")
        script = (root / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn('id="actions-queues-refresh"', html)
        self.assertIn('id="actions-pending-refresh"', html)
        self.assertIn('api("/api/v1/actions/queues")', script)
        self.assertIn('api("/api/v1/actions/pending/cancel"', script)
        self.assertIn('api("/api/v1/actions/queues/"+(queue.paused?"resume":"pause")', script)



class NativeActionTimerDiagnosticsTests(unittest.TestCase):
    def test_timer_health_is_in_runtime_health_response_and_dashboard(self):
        import pathlib
        root = pathlib.Path(__file__).resolve().parents[1]
        service = (root / "action_service.py").read_text(encoding="utf-8")
        scheduler = (root / "action_timer_scheduler.py").read_text(encoding="utf-8")
        dashboard = (root / "web/assets/js/app.js").read_text(encoding="utf-8")
        self.assertIn('"timers": self.timer_scheduler.snapshot()', service)
        self.assertIn('"next_fire_in_seconds"', scheduler)
        self.assertIn('line("Timer scheduler"', dashboard)
        self.assertIn('line("Next timer"', dashboard)
        self.assertIn('"next_fires_truncated"', scheduler)



class NativeActionTimerOverlapDashboardTests(unittest.TestCase):
    def test_overlap_counter_is_visible_in_runtime_health(self):
        import pathlib
        root = pathlib.Path(__file__).resolve().parents[1]
        dashboard = (root / "web/assets/js/app.js").read_text(encoding="utf-8")
        self.assertIn('line("Timer ticks skipped (action already active)"', dashboard)



class NativeActionTimerRestartPolicyDashboardTests(unittest.TestCase):
    def test_restart_and_missed_tick_policy_are_visible(self):
        import pathlib
        root = pathlib.Path(__file__).resolve().parents[1]
        dashboard = (root / "web/assets/js/app.js").read_text(encoding="utf-8")
        self.assertIn('line("Timer restart policy"', dashboard)
        self.assertIn('line("Missed ticks"', dashboard)
        self.assertIn('line("Persisted deadlines"', dashboard)



class NativeActionShutdownHealthDashboardTests(unittest.TestCase):
    def test_incomplete_shutdown_diagnostics_are_visible(self):
        import pathlib
        root = pathlib.Path(__file__).resolve().parents[1]
        dashboard = (root / "web/assets/js/app.js").read_text(encoding="utf-8")
        self.assertIn('line("Shutdown state"', dashboard)
        self.assertIn('line("Shutdown wait"', dashboard)
        self.assertIn('line("Queue shutdown mode"', dashboard)


    def test_outbox_backup_export_reports_degraded_state(self):
        outbox = Mock()
        outbox.export_backup.side_effect = OSError("degraded")
        outbox.snapshot.return_value = {
            "status": "degraded", "storage_degraded": True, "restart_required": True,
        }
        with patch.object(webapp, "RECOVERY_CHECKPOINT_OUTBOX", outbox), patch.object(webapp, "WEB_AUTH_MODE", "lan"):
            captured, body = WaitressWSGIAdapterTests._request(
                "/api/v1/actions/invocations/recovery-audit/checkpoint/outbox/backup")
        self.assertTrue(captured["status"].startswith("503 "), body.decode())
        result = json.loads(body)
        self.assertEqual(result["outbox_status"], "degraded")
        self.assertTrue(result["storage_degraded"])
        self.assertTrue(result["restart_required"])
        self.assertFalse(result["replayed"])

    def test_outbox_preview_reports_degraded_state(self):
        outbox = Mock()
        outbox.preview_restore.side_effect = OSError("degraded")
        outbox.snapshot.return_value = {
            "status": "degraded", "storage_degraded": True, "restart_required": True,
        }
        with patch.object(webapp, "RECOVERY_CHECKPOINT_OUTBOX", outbox), patch.object(webapp, "WEB_AUTH_MODE", "lan"):
            captured, body = WaitressWSGIAdapterTests._request(
                "/api/v1/actions/invocations/recovery-audit/checkpoint/outbox/restore/preview",
                method="POST", headers={"Content-Type": "application/json"},
                body=json.dumps({"backup": {"schema_version": 1}}).encode())
        self.assertTrue(captured["status"].startswith("503 "), body.decode())
        result = json.loads(body)
        self.assertEqual(result["outbox_status"], "degraded")
        self.assertTrue(result["storage_degraded"])
        self.assertTrue(result["restart_required"])





class NativeActionsReferenceCatalogueTests(unittest.TestCase):
    def test_reference_catalogue_endpoint_is_authenticated_and_bounded(self):
        source = (Path(__file__).resolve().parents[1] / "webapp.py").read_text(encoding="utf-8")
        self.assertIn('if self.path == "/api/v1/actions/catalogue/core":', source)
        self.assertIn('catalogue.get("kind") != "documentation-reference-index"', source)
        self.assertIn('len(catalogue["records"]) > 200', source)
        self.assertLess(source.index("if not self.authorized()"), source.index('if self.path == "/api/v1/actions/catalogue/core":'))

    def test_core_catalogue_is_packaged_in_container(self):
        dockerfile = (Path(__file__).resolve().parents[1] / "Dockerfile").read_text(encoding="utf-8")
        self.assertIn("COPY data/reference /app/data/reference", dockerfile)

    def test_actions_ui_labels_reference_entries_as_non_executable(self):
        root = Path(__file__).resolve().parents[1]
        html = (root / "web" / "index.html").read_text(encoding="utf-8")
        script = (root / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn('id="actions-catalogue-search"', html)
        self.assertIn('id="actions-catalogue-categories"', html)
        self.assertIn('id="actions-catalogue-results"', html)
        self.assertIn("Reference only · not executable", script)
        self.assertIn('/api/v1/actions/catalogue/core', script)


class NativeActionHistoryApiTests(unittest.TestCase):
    def test_history_read_api_is_authenticated_and_bounded(self):
        source = (Path(__file__).resolve().parents[1] / "webapp.py").read_text(encoding="utf-8")
        self.assertIn('urlsplit(self.path).path == "/api/v1/actions/history"', source)
        self.assertIn('ACTION_EXECUTION_HISTORY.snapshot(limit=limit)', source)
        self.assertIn('if not self.authorized()', source)

    def test_history_clear_requires_revision_and_origin_guard(self):
        source = (Path(__file__).resolve().parents[1] / "webapp.py").read_text(encoding="utf-8")
        self.assertIn('"/api/v1/actions/history/clear"', source)
        self.assertIn('set(payload) != {"expected_revision"}', source)
        self.assertIn('ACTION_EXECUTION_HISTORY.clear(expected_revision=payload["expected_revision"])', source)
        self.assertIn("if not self.mutation_origin_allowed():", source)

    def test_history_ui_has_refresh_limit_and_confirmed_clear(self):
        root = Path(__file__).resolve().parents[1]
        html = (root / "web" / "index.html").read_text(encoding="utf-8")
        script = (root / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn('id="actions-history-limit"', html)
        self.assertIn('id="actions-history-refresh"', html)
        self.assertIn('id="actions-history-clear"', html)
        self.assertIn('"/api/v1/actions/history?limit="+encodeURIComponent(limit)', script)
        self.assertIn("Clear all retained native action execution history?", script)


class NativeSubscriptionTriggerEditorTests(unittest.TestCase):
    def test_subscription_trigger_has_typed_tier_and_gift_controls(self):
        from pathlib import Path
        source = Path("web/assets/js/app.js").read_text(encoding="utf-8")
        self.assertIn('trigger.type==="channel.subscription"', source)
        self.assertIn('"Tier 1"', source)
        self.assertIn('"Gifted"', source)
        self.assertIn('"is_gift"', source)


class FollowRaidTriggerEditorTests(unittest.TestCase):
    def test_follow_and_raid_have_typed_filter_controls(self):
        from pathlib import Path
        source = Path("web/assets/js/app.js").read_text(encoding="utf-8")
        self.assertIn('trigger.type==="channel.follow"', source)
        self.assertIn('trigger.type==="channel.raid"', source)
        self.assertIn('"source_channel_id"', source)
        self.assertIn('"minimum_viewers"', source)
        self.assertIn('"maximum_viewers"', source)


class StreamLifecycleTriggerEditorTests(unittest.TestCase):
    def test_online_and_offline_triggers_have_typed_identity_controls(self):
        from pathlib import Path
        source = Path("web/assets/js/app.js").read_text(encoding="utf-8")
        self.assertIn('trigger.type==="stream.online"||trigger.type==="stream.offline"', source)
        self.assertIn('"channel_id"', source)


class OfflineSafeActionEditorTests(unittest.TestCase):
    def test_offline_safe_option_is_exposed_and_persisted_by_editor(self):
        from pathlib import Path
        html = Path("web/index.html").read_text(encoding="utf-8")
        js = Path("web/assets/js/app.js").read_text(encoding="utf-8")
        self.assertIn('id="actions-offline-safe"', html)
        self.assertIn('offline_safe:byId("actions-offline-safe").checked', js)
        self.assertIn('a.options.offline_safe===true', js)


class TwitchModerationOAuthSurfaceTests(unittest.TestCase):
    def test_moderation_grant_isolated_from_existing_oauth_grants(self):
        self.assertNotEqual(webapp.TWITCH_MODERATION_OAUTH.store.path, webapp.TWITCH_USER_OAUTH.store.path)
        self.assertNotEqual(webapp.TWITCH_MODERATION_OAUTH.store.path, webapp.TWITCH_BROADCASTER_OAUTH.store.path)
        self.assertEqual(webapp.TWITCH_MODERATION_OAUTH.required_scopes, frozenset({"moderator:manage:banned_users"}))

    def test_moderation_connect_status_disconnect_routes_are_registered(self):
        source = Path("webapp.py").read_text(encoding="utf-8")
        for route in ("/api/v1/twitch/oauth/moderation/connect",
                      "/api/v1/twitch/oauth/moderation/status",
                      "/api/v1/twitch/oauth/moderation/disconnect"):
            self.assertIn(route, source)
        self.assertIn("TWITCH_MODERATION_OAUTH_TRANSACTIONS.consume", source)


class NativeModerationActionEditorTests(unittest.TestCase):
    def test_ban_and_unban_are_available_with_safe_event_targeting(self):
        html = Path("web/index.html").read_text(encoding="utf-8")
        js = Path("web/assets/js/app.js").read_text(encoding="utf-8")
        self.assertIn('value="moderation.ban"', html)
        self.assertIn('value="moderation.unban"', html)
        self.assertIn('step.type==="moderation.ban"', js)
        self.assertIn('step.type==="moderation.unban"', js)
        self.assertIn('operator_confirmed:confirmed.checked', js)
        self.assertIn('verified actor ID from the triggering event', js)


class ModerationAuditSurfaceTests(unittest.TestCase):
    def test_authenticated_moderation_audit_route_and_dashboard_panel_exist(self):
        source = Path("webapp.py").read_text(encoding="utf-8")
        html = Path("web/index.html").read_text(encoding="utf-8")
        js = Path("web/assets/js/app.js").read_text(encoding="utf-8")
        self.assertIn("/api/v1/actions/moderation-audit", source)
        self.assertIn("MODERATION_AUDIT.snapshot", source)
        self.assertIn('id="actions-moderation-audit-list"', html)
        self.assertIn("/api/v1/actions/moderation-audit?limit=100", js)
        self.assertIn("target_fingerprint", js)


class OBSDashboardLiveTransportRenderingTests(unittest.TestCase):
    def test_runtime_poll_updates_dashboard_obs_transport_state(self):
        source = (Path(webapp.__file__).parent / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn('runtime.obs_event_transport', source)
        self.assertIn('dashboardObsDetail.textContent', source)
        self.assertIn('"Event transport reconnecting"', source)
        self.assertIn('"Event transport connected"', source)


class OBSRuntimeHealthEndpointContractTests(unittest.TestCase):
    def test_obs_status_includes_runtime_transport_health_without_credentials(self):
        source = Path(webapp.__file__).read_text(encoding="utf-8")
        self.assertIn('self.path == "/api/v1/obs/status"', source)
        self.assertIn('"runtime_transport": transport', source)
        self.assertIn('runtime_snapshot.get("obs_event_transport", {})', source)

    def test_obs_status_degrades_when_runtime_snapshot_is_unavailable(self):
        source = Path(webapp.__file__).read_text(encoding="utf-8")
        self.assertIn('{"state": "unavailable", "configured": False}', source)


class NativeActionsHealthEndpointContractTests(unittest.TestCase):
    def test_authenticated_actions_health_route_uses_runtime_health_snapshot(self):
        source = Path(webapp.__file__).read_text(encoding="utf-8")
        self.assertIn('self.path == "/api/v1/actions/health"', source)
        self.assertIn("runtime.native_action_service.health_snapshot()", source)
        self.assertIn('"last_failure_category": None', source)

    def test_actions_health_panel_and_refresh_are_present(self):
        root = Path(webapp.__file__).parent
        html = (root / "web" / "index.html").read_text(encoding="utf-8")
        js = (root / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn('id="actions-runtime-health"', html)
        self.assertIn('api("/api/v1/actions/health")', js)
        self.assertIn("History persistence", js)
        self.assertIn("History writes", js)


class ActionsQueueHealthDashboardTests(unittest.TestCase):
    def test_dashboard_health_panel_renders_queue_degradation_fields(self):
        root = Path(webapp.__file__).parent
        script = (root / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        for field in ("oldest_pending_age_seconds", "oldest_running_age_seconds", "pending_over_120_seconds", "running_over_300_seconds", "worker_threads_alive", "retained_job_records", "degraded_reasons"):
            with self.subTest(field=field): self.assertIn(field, script)

class ActionsLiveProgressDashboardTests(unittest.TestCase):
    def test_pending_panel_renders_current_subaction_progress(self):
        source = (Path(webapp.__file__).parent / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn('job.status==="running"&&job.progress', source)
        self.assertIn('"Current sub-action: "', source)

    def test_pending_panel_refreshes_while_visible_and_shows_elapsed_time(self):
        source = (Path(webapp.__file__).parent / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn('window.setInterval(()=>void refreshNativePending(),2000)', source)
        self.assertIn('window.clearInterval(pendingRefreshTimer)', source)
        self.assertIn('job.progress.step_elapsed_seconds', source)
        self.assertIn('job.elapsed_seconds', source)
        self.assertIn('nested depth', source)

class ActionsTriggerOrganizationTests(unittest.TestCase):
    def test_trigger_rows_support_reordering_duplication_and_removal(self):
        source = (Path(webapp.__file__).parent / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn('make("button","Move up","secondary")', source)
        self.assertIn('make("button","Move down","secondary")', source)
        self.assertIn('make("button","Duplicate trigger","secondary")', source)
        self.assertIn('copy.id="trigger-"+crypto.randomUUID()', source)
        self.assertIn('a.triggers.splice(index,1)', source)


class ActionsSubactionOrganizationTests(unittest.TestCase):
    def test_subactions_can_be_duplicated_with_recursive_fresh_ids(self):
        source = (Path(webapp.__file__).parent / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn('make("button","Duplicate","secondary")', source)
        self.assertIn('const clone=JSON.parse(JSON.stringify(step))', source)
        self.assertIn('const regenerateIds=node=>', source)
        self.assertIn('node.children.forEach(regenerateIds)', source)
        self.assertIn('items.splice(index+1,0,clone)', source)


class ActionsSubactionDragDropTests(unittest.TestCase):
    def test_subaction_drag_drop_reorders_only_within_current_parent_sequence(self):
        source = (Path(webapp.__file__).parent / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn('dragHandle.draggable=true', source)
        self.assertIn('event.dataTransfer.setData("text/plain",String(index))', source)
        self.assertIn('event.stopPropagation()', source)
        self.assertIn('const moved=items.splice(from,1)[0]', source)
        self.assertIn('items.splice(destination,0,moved)', source)
        self.assertIn('Keyboard users can use the move buttons.', source)


class ReusableSubactionSetApiContractTests(unittest.TestCase):
    def test_authenticated_revisioned_set_endpoints_and_audit(self):
        source = (Path(webapp.__file__).parent / "webapp.py").read_text(encoding="utf-8")
        self.assertIn('self.path == "/api/v1/actions/subaction-sets"', source)
        self.assertIn('self.path == "/api/v1/actions/subaction-sets/save"', source)
        self.assertIn('self.path == "/api/v1/actions/subaction-sets/delete"', source)
        self.assertIn('REUSABLE_SUBACTION_SET_STORE.save(payload["set"], payload["expected_revision"])', source)
        self.assertIn('REUSABLE_SUBACTION_SET_STORE.delete(payload["set_id"], payload["expected_revision"])', source)
        self.assertIn('native_reusable_subaction_set_saved', source)
        self.assertIn('native_reusable_subaction_set_deleted', source)


class ReusableSubactionSetEditorTests(unittest.TestCase):
    def test_editor_can_save_browse_insert_and_delete_reusable_sets(self):
        source = (Path(webapp.__file__).parent / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        page = (Path(webapp.__file__).parent / "web" / "index.html").read_text(encoding="utf-8")
        self.assertIn('"/api/v1/actions/subaction-sets/save"', source)
        self.assertIn('"/api/v1/actions/subaction-sets/delete"', source)
        self.assertIn('"/api/v1/actions/subaction-sets"', source)
        self.assertIn('const regenerateSubactionIds=items=>items.forEach', source)
        self.assertIn('action.subactions.push(...copies)', source)
        self.assertIn('actions-save-subaction-set', page)
        self.assertIn('actions-insert-subaction-set', page)
        self.assertIn('actions-delete-subaction-set', page)
        self.assertIn('Save workflow as reusable set', page)

    def test_reusable_set_import_regenerates_nested_ids(self):
        source = (Path(webapp.__file__).parent / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn('if(Array.isArray(node.children))regenerateSubactionIds(node.children)', source)
        self.assertIn('JSON.parse(JSON.stringify(item.subactions))', source)
        self.assertIn('Save the action to persist the insertion.', source)


class ReusableSubactionSelectionTests(unittest.TestCase):
    def test_selected_step_templates_preserve_nested_groups(self):
        source = (Path(webapp.__file__).parent / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        page = (Path(webapp.__file__).parent / "web" / "index.html").read_text(encoding="utf-8")
        self.assertIn('state.selectedSetStepIds.has(step.id)', source)
        self.assertIn('state.selectedSetStepIds.add(step.id)', source)
        self.assertIn('const collectSelectedSetSteps=(items)=>', source)
        self.assertIn('if(step.type==="group"&&Array.isArray(step.children))', source)
        self.assertIn('shell.children=children', source)
        self.assertIn('actions-save-selected-subaction-set', page)
        self.assertIn('saveSelectedStepsAsSet()', source)


class ReusableSubactionSelectionIsolationTests(unittest.TestCase):
    def test_selected_step_state_is_cleared_when_action_changes(self):
        source = (Path(webapp.__file__).parent / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn('const select=id=>{state.selectedSetStepIds.clear();byId("actions-save-selected-subaction-set").disabled=true;', source)
        self.assertIn('const newAction=()=>{state.selectedSetStepIds.clear();', source)
        self.assertIn('state.dirty=false;state.selectedSetStepIds.clear();', source)


class ReusableSubactionSetEditingTests(unittest.TestCase):
    def test_existing_template_can_be_renamed_and_updated_without_new_identity(self):
        root = Path(webapp.__file__).parent
        source = (root / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        page = (root / "web" / "index.html").read_text(encoding="utf-8")
        self.assertIn("const updateSelectedSubactionSet=async()=>", source)
        self.assertIn('id:item.id,name,description,subactions', source)
        self.assertIn('expected_revision:state.setsRevision', source)
        self.assertIn("collectSelectedSetSteps(action.subactions)", source)
        self.assertIn('id="actions-edit-set-name"', page)
        self.assertIn('id="actions-edit-set-description"', page)
        self.assertIn('id="actions-update-subaction-set"', page)
        self.assertIn("Template edits never modify existing actions automatically.", page)

    def test_template_editor_is_disabled_without_a_selected_template(self):
        source = (Path(webapp.__file__).parent / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn('byId("actions-update-subaction-set").disabled=!current', source)
        self.assertIn('byId("actions-edit-set-name").disabled=!current', source)
        self.assertIn('byId("actions-edit-set-description").disabled=!current', source)


class ReusableSubactionSetPortabilityApiTests(unittest.TestCase):
    def test_export_import_api_and_dashboard_controls(self):
        root = Path(webapp.__file__).parent
        app = (root / "webapp.py").read_text(encoding="utf-8")
        page = (root / "web" / "index.html").read_text(encoding="utf-8")
        script = (root / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn('/api/v1/actions/subaction-sets/export', app)
        self.assertIn('/api/v1/actions/subaction-sets/import', app)
        self.assertIn('id="actions-export-subaction-sets"', page)
        self.assertIn('id="actions-import-subaction-sets"', page)
        self.assertIn('id="actions-import-conflict"', page)
        self.assertIn('native_reusable_subaction_sets_imported', app)
        self.assertIn('native-subaction-sets.json', script)
        self.assertIn('expected_revision:state.setsRevision', script)


class ReusableSubactionSetLibrarySearchTests(unittest.TestCase):
    def test_dashboard_supports_search_category_filter_and_metadata_editing(self):
        root = Path(webapp.__file__).parent
        page = (root / "web" / "index.html").read_text(encoding="utf-8")
        script = (root / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn('id="actions-subaction-set-search"', page)
        self.assertIn('id="actions-subaction-set-category-filter"', page)
        self.assertIn('id="actions-edit-set-category"', page)
        self.assertIn('id="actions-edit-set-tags"', page)
        self.assertIn('item.name,item.description,item.category,...(item.tags||[])', script)
        self.assertIn('byId("actions-subaction-set-search").addEventListener("input",renderSubactionSets)', script)
        self.assertIn('category,tags,subactions', script)


class NativeActionSubactionFavoritesTests(unittest.TestCase):
    def test_favorites_and_recent_subactions_have_browser_local_controls(self):
        root = Path(webapp.__file__).parent
        page = (root / "web" / "index.html").read_text(encoding="utf-8")
        script = (root / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn('id="actions-favorite-steps"', page)
        self.assertIn('id="actions-recent-steps"', page)
        self.assertIn('native-action-favorite-types', script)
        self.assertIn('native-action-recent-types', script)
        self.assertIn('const recordRecentType=type=>', script)
        self.assertIn('const quickAddStep=type=>', script)
        self.assertIn('☆ Add favorite', script)
        self.assertIn('slice(0,5)', script)


class NativeActionSubactionHelpTests(unittest.TestCase):
    def test_subaction_help_documents_purpose_configuration_and_requirements(self):
        root = Path(webapp.__file__).parent
        page = (root / "web" / "index.html").read_text(encoding="utf-8")
        script = (root / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn('id="actions-step-help"', page)
        self.assertIn('const subactionHelp={', script)
        for action_type in ("chat.send", "chat.reply", "moderation.timeout", "moderation.ban", "moderation.unban", "delay", "random.number", "variable.set", "variable.increment", "log.write", "action.run", "group"):
            self.assertIn('"'+action_type+'":{purpose:', script)
        self.assertIn('["Requirements",help.requirements]', script)
        self.assertIn('row.append(helpDetails)', script)
        self.assertIn('renderSubactionHelp(byId("actions-step-type").value)', script)


class NativeActionUndoRedoTests(unittest.TestCase):
    def test_editor_exposes_undo_redo_and_bounded_draft_history(self):
        root = Path(webapp.__file__).parent
        page = (root / "web" / "index.html").read_text(encoding="utf-8")
        script = (root / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn('id="actions-undo"', page)
        self.assertIn('id="actions-redo"', page)
        self.assertIn('undoStack:[],redoStack:[],lastSnapshot:null', script)
        self.assertIn('if(state.undoStack.length>100)state.undoStack.shift()', script)
        self.assertIn('const undoDraft=()=>', script)
        self.assertIn('const redoDraft=()=>', script)
        self.assertIn('const restoreDraftSnapshot=', script)
        self.assertIn('resetDraftHistory();render();status("Loaded "', script)
        self.assertIn('state.actions=data.actions;state.dirty=false;resetDraftHistory()', script)
        self.assertIn('byId("actions-undo").addEventListener("click",undoDraft)', script)
        self.assertIn('byId("actions-redo").addEventListener("click",redoDraft)', script)

    def test_undo_redo_reconciles_metadata_and_recursive_editor_selections(self):
        script = (Path(webapp.__file__).parent / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        restore_start = script.index("const restoreDraftSnapshot=")
        restore_end = script.index("const undoDraft=", restore_start)
        restore = script[restore_start:restore_end]
        self.assertIn("state.actions[index]=restored", restore)
        self.assertIn("pruneSubactionSelections(restored)", restore)
        self.assertIn("state.selectedTriggerIds.forEach", restore)
        self.assertIn("if(state.targetElseId)", restore)
        self.assertIn("target?.type!==\"condition\"", restore)
        self.assertIn("if(state.targetGroupId)", restore)
        self.assertIn("!Array.isArray(target.children)", restore)
        self.assertIn("refreshBulkControls();updateUndoRedo();render()", restore)
        self.assertIn('const draftSnapshot=()=>{const action=selected();return action?JSON.stringify(action):null}', script)
        self.assertIn('const syncDraftField=event=>', script)
        for field in ("actions-name", "actions-group", "actions-queue", "actions-enabled",
                      "actions-concurrent", "actions-always-run", "actions-exclude-history",
                      "actions-offline-safe", "actions-weight"):
            self.assertIn('"'+field+'"', script)
        self.assertIn("state.selectedSetStepIds.forEach", script)

    def test_new_action_and_persisted_boundaries_reset_undo_redo_history(self):
        script = (Path(webapp.__file__).parent / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        new_start = script.index("const newAction=")
        new_end = script.index("const save=async()=>", new_start)
        new_action = script[new_start:new_end]
        self.assertIn("state.actions.push(", new_action)
        self.assertIn("state.selectedId=id", new_action)
        self.assertIn("resetDraftHistory();render()", new_action)
        save_start = script.index("const save=async()=>")
        save_end = script.index("let pendingActionGroupImport", save_start)
        save = script[save_start:save_end]
        self.assertIn("state.dirty=false;resetDraftHistory();render()", save)
        remove_start = script.index("const remove=async()=>")
        remove_end = script.index('byId("actions-save-subaction-set")', remove_start)
        remove = script[remove_start:remove_end]
        self.assertIn("state.actions=data.actions", remove)
        self.assertIn("state.selectedId=state.actions[0]?.id||null", remove)
        self.assertIn("clearInsertionTarget();clearEditorSelections();resetDraftHistory();render()", remove)
        self.assertIn("const select=id=>{clearInsertionTarget();clearEditorSelections();state.selectedId=id;resetDraftHistory();render()", script)

    def test_save_all_uses_single_atomic_revision_checked_request(self):
        script = (Path(webapp.__file__).parent / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        start = script.index("const saveAllDrafts=async()=>")
        end = script.index('const remove=async()=>', start)
        save_all = script[start:end]
        self.assertIn('api("/api/v1/actions/definitions/save-all"', save_all)
        self.assertIn("actions:drafts,expected_revision:state.revision", save_all)
        self.assertNotIn('api("/api/v1/actions/definitions/save"', save_all)
        self.assertIn("Saved all "+'"+drafts.length+" action definition(s) atomically.', save_all)
        self.assertIn("Refresh action definitions before retrying to verify the saved state.", save_all)

    def test_save_all_reconciles_concurrent_edits_without_overwriting_current_selection(self):
        script = (Path(webapp.__file__).parent / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        start = script.index("const saveAllDrafts=async()=>")
        end = script.index('const remove=async()=>', start)
        save_all = script[start:end]
        self.assertIn("const baselineById=new Map(drafts.map(action=>[action.id,JSON.stringify(action)]))", save_all)
        self.assertIn("const selectedAtStart=state.selectedId", save_all)
        self.assertIn("const reconcile=(server,local)=>", save_all)
        self.assertIn("JSON.stringify(current)!==baseline?current:stored", save_all)
        self.assertIn("local.forEach(action=>{if(!mergedIds.has(action.id)&&!baselineById.has(action.id))merged.push(action)})", save_all)
        self.assertIn("const localActions=state.actions", save_all)
        self.assertIn("state.actions=reconcile(response.actions,localActions)", save_all)
        self.assertNotIn("state.selectedId=selectedId", save_all)
        self.assertIn("Changes made during Save All remain as unsaved drafts.", save_all)
        self.assertIn("Save All was rejected because another edit changed the action store.", save_all)

    def test_delete_and_duplicate_are_blocked_while_save_all_is_in_flight(self):
        script = (Path(webapp.__file__).parent / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn("saveAllInFlight:false", script)
        self.assertIn('byId("actions-delete").disabled=!enabled||state.saveAllInFlight||!selected()', script)
        self.assertIn('byId("actions-duplicate").disabled=!enabled||state.saveAllInFlight||!selected()||state.dirty', script)
        save_start = script.index("const saveAllDrafts=async()=>")
        save_end = script.index("const remove=async()=>", save_start)
        save_all = script[save_start:save_end]
        self.assertIn("state.saveAllInFlight=true", save_all)
        self.assertIn('byId("actions-delete").disabled=true;byId("actions-duplicate").disabled=true', save_all)
        self.assertIn("state.saveAllInFlight=false", save_all)
        self.assertIn("setEnabled(hasDashboardSession())", save_all)
        remove_start = script.index("const remove=async()=>")
        remove_end = script.index('byId("actions-save-subaction-set")', remove_start)
        self.assertIn("if(state.saveAllInFlight)", script[remove_start:remove_end])
        duplicate_start = script.index("const duplicate=async()=>")
        duplicate_end = script.index('byId("actions-new").addEventListener', duplicate_start)
        self.assertIn("if(state.saveAllInFlight)", script[duplicate_start:duplicate_end])
        self.assertIn("Deletion is paused until Save All finishes.", script)
        self.assertIn("Duplication is paused until Save All finishes.", script)

    def test_other_definition_writes_are_serialized_against_save_all(self):
        script = (Path(webapp.__file__).parent / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        save_start = script.index("const save=async()=>")
        save_end = script.index("let pendingActionGroupImport=null", save_start)
        self.assertIn("if(state.saveAllInFlight)", script[save_start:save_end])
        group_start = script.index("const applyActionGroupImport=async()=>")
        group_end = script.index("const exportCurrentActionGroup=async()=>", group_start)
        self.assertIn("if(state.saveAllInFlight)", script[group_start:group_end])
        restore_start = script.index("const applyActionStoreRestore=async()=>")
        restore_end = script.index("const saveAllDrafts=async()=>", restore_start)
        self.assertIn("if(state.saveAllInFlight)", script[restore_start:restore_end])
        save_all_start = restore_end
        save_all_end = script.index("const remove=async()=>", save_all_start)
        self.assertIn("if(state.saveAllInFlight)", script[save_all_start:save_all_end])
        self.assertIn("Single-action saving is paused until Save All finishes.", script)
        self.assertIn("Group import is paused until Save All finishes.", script)
        self.assertIn("Backup restoration is paused until Save All finishes.", script)
        self.assertIn("Save All is already in progress.", script)


class NativeActionReusableSetConcurrencyTests(unittest.TestCase):
    def test_reusable_set_mutations_are_serialized_and_controls_keep_access_gate(self):
        script = (Path(webapp.__file__).parent / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn("setsWriteInFlight:false,setsLoadGeneration:0", script)
        self.assertIn("const withSubactionSetWrite=async operation=>", script)
        self.assertIn("if(state.setsWriteInFlight)", script)
        self.assertIn("state.setsWriteInFlight=true;state.setsLoadGeneration++;renderSubactionSets()", script)
        self.assertIn("finally{state.setsWriteInFlight=false;state.setsLoadGeneration++;renderSubactionSets()}", script)
        for listener in (
            "withSubactionSetWrite(saveSelectedSubactionSet)",
            "withSubactionSetWrite(saveSelectedStepsAsSet)",
            "withSubactionSetWrite(deleteSelectedSubactionSet)",
            "withSubactionSetWrite(updateSelectedSubactionSet)",
            "withSubactionSetWrite(importSubactionSets)",
        ):
            self.assertIn(listener, script)
        self.assertIn("const canEditSets=hasDashboardSession()&&!state.setsWriteInFlight", script)
        self.assertIn("byId(\"actions-insert-subaction-set\").disabled=!canEditSets", script)
        self.assertIn("byId(\"actions-delete-subaction-set\").disabled=!canEditSets", script)


    def test_reusable_set_import_body_limit_matches_export_package_bound(self):
        app = (Path(webapp.__file__).parent / "webapp.py").read_text(encoding="utf-8")
        self.assertIn("from reusable_subaction_sets import MAX_BUNDLE_BYTES, ReusableSubactionSetStore", app)
        self.assertIn('if self.path == "/api/v1/actions/subaction-sets/import":\n            body_limit = MAX_BUNDLE_BYTES + 1024', app)

    def test_reusable_export_download_keeps_blob_url_alive_and_import_limit_matches_package(self):
        script = (Path(webapp.__file__).parent / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn('window.setTimeout(()=>URL.revokeObjectURL(url),1000)', script)
        self.assertIn('if(file.size>50*1024*1024+128*1024)', script)
        self.assertIn('one validated library snapshot', script)

    def test_reusable_import_confirmation_discloses_conflicts_before_replace(self):
        script = (Path(webapp.__file__).parent / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn('const existingById=new Map(state.sets.map(item=>[String(item.id).toLowerCase(),item]));', script)
        self.assertIn('const conflicts=Array.isArray(bundle?.sets)?bundle.sets.filter', script)
        self.assertIn('conflict==="replace"&&conflicts.length', script)
        self.assertIn('Existing library IDs will be preserved.', script)
        self.assertIn('conflicting template(s) will be skipped; existing content will remain unchanged.', script)
        self.assertIn('if(!window.confirm("Import reusable templates using the \'"+conflict+"\' conflict policy?"+conflictSummary', script)

    def test_reusable_set_refresh_ignores_stale_responses_and_write_overlap(self):
        script = (Path(webapp.__file__).parent / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn("if(state.setsWriteInFlight)return;", script)
        self.assertIn("const generation=++state.setsLoadGeneration;", script)
        self.assertIn("if(generation!==state.setsLoadGeneration||state.setsWriteInFlight)return;", script)
        self.assertIn("if(generation===state.setsLoadGeneration&&!state.setsWriteInFlight)", script)
        self.assertIn('if(!Number.isInteger(data.revision)||!Array.isArray(data.sets))throw new Error("Invalid reusable-set response.")', script)

    def test_reusable_set_writes_invalidate_in_flight_refreshes(self):
        script = (Path(webapp.__file__).parent / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn("state.setsWriteInFlight=true;state.setsLoadGeneration++", script)
        self.assertIn("state.setsWriteInFlight=false;state.setsLoadGeneration++", script)
        self.assertIn("state.setsRevision=data.revision;state.sets=data.sets", script)


    def test_reusable_set_save_does_not_clear_new_action_selection_state(self):
        script = (Path(webapp.__file__).parent / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn("const actionId=action.id;", script)
        self.assertIn("if(state.selectedId===actionId){state.selectedSetStepIds.clear();renderDetail()}", script)
        self.assertIn("state.setsRevision=data.revision;state.sets=data.sets;\n   if(state.selectedId===actionId)", script)

    def test_reusable_set_update_only_clears_selection_for_source_action(self):
        script = (Path(webapp.__file__).parent / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn("const action=selected(),actionId=selected()?.id||null;", script)
        self.assertIn("if(actionId&&state.selectedId===actionId)state.selectedSetStepIds.clear();", script)


    def test_nested_insertion_targets_are_bound_to_their_source_action(self):
        script = (Path(webapp.__file__).parent / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn("targetElseId:null,targetGroupId:null,targetActionId:null", script)
        self.assertIn("const clearInsertionTarget=()=>{state.targetElseId=null;state.targetGroupId=null;state.targetActionId=null}", script)
        self.assertIn("targetActionId!==action.id", script)
        self.assertIn("state.targetActionId=state.selectedId", script)
        self.assertIn("The insertion target belongs to a different action.", script)

    def test_nested_group_and_condition_branch_targets_record_action_identity(self):
        script = (Path(webapp.__file__).parent / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn('state.targetGroupId=step.id;state.targetActionId=state.selectedId', script)
        self.assertIn('state.targetElseId=step.id;state.targetActionId=state.selectedId', script)
        self.assertIn('const elseId=state.targetElseId,groupId=state.targetGroupId,targetActionId=state.targetActionId;', script)


    def test_insertion_target_is_revalidated_after_undo_and_redo(self):
        script = (Path(webapp.__file__).parent / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn("const validateInsertionTarget=action=>", script)
        self.assertIn("validateInsertionTarget(restored);", script)
        self.assertIn("if(state.targetActionId!==action.id){clearInsertionTarget();return false}", script)

    def test_removing_or_cutting_target_ancestor_clears_nested_insertion_target(self):
        script = (Path(webapp.__file__).parent / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn("const clearInsertionTargetIfRemoved=item=>", script)
        self.assertIn("if(kind===\"subaction\")clearInsertionTargetIfRemoved(item)", script)
        self.assertIn("remove.addEventListener(\"click\",()=>{clearInsertionTargetIfRemoved(step);", script)

    def test_nested_target_survives_removal_of_unrelated_sibling(self):
        script = (Path(webapp.__file__).parent / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn("if(targetId&&findNestedStep([item],targetId))clearInsertionTarget();", script)
        self.assertIn("const targetId=state.targetElseId||state.targetGroupId;", script)


    def test_bulk_delete_clears_nested_insertion_target_when_ancestor_removed(self):
        script = (Path(webapp.__file__).parent / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn('if(kind==="subaction")clearInsertionTargetIfRemoved(items[i]);items.splice(i,1)', script)

    def test_drag_reorder_preserves_target_identity_and_bulk_reorder_does_not_delete_nodes(self):
        script = (Path(webapp.__file__).parent / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn('const moved=items.splice(from,1)[0];const destination=from<index?index-1:index;', script)
        self.assertIn('items.splice(destination,0,moved);draggedIndex=null;markDirty();renderDetail();', script)
        self.assertIn('else if(operation==="up")', script)
        self.assertIn('else if(operation==="down")', script)


    def test_reusable_insertion_reserves_all_existing_action_ids_and_both_branches(self):
        script = (Path(webapp.__file__).parent / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn("const regenerateSubactionIds=(items,reservedIds=new Set())=>{", script)
        self.assertIn('new Set(collectIds(action.subactions,"subaction",[]).map(id=>String(id).toLowerCase()))', script)
        self.assertIn("if(Array.isArray(node.children))regenerateSubactionIds(node.children,reservedIds);", script)
        self.assertIn("if(Array.isArray(node.else_children))regenerateSubactionIds(node.else_children,reservedIds);", script)
        self.assertIn("reservedIds.add(nextId.toLowerCase());", script)
        self.assertIn("attempts>32", script)
        self.assertIn("Nothing was inserted.", script)

    def test_overlapping_reusable_selection_emits_selected_ancestor_once(self):
        script = (Path(webapp.__file__).parent / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn("const collectSelectedSetSteps=(items,selectedIds=state.selectedSetStepIds)=>{", script)
        self.assertIn("if(selectedIds.has(step.id)){result.push(JSON.parse(JSON.stringify(step)));return}", script)
        self.assertIn("shell.children=collectSelectedSetSteps(step.children||[],selectedIds);", script)
        self.assertIn('if(step.type==="condition")shell.else_children=collectSelectedSetSteps(step.else_children||[],selectedIds);', script)

    def test_reusable_selection_preserves_partial_true_and_else_branch_structure(self):
        script = (Path(webapp.__file__).parent / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn("if(shell.children.length||(Array.isArray(shell.else_children)&&shell.else_children.length))result.push(shell);", script)
        self.assertIn("const steps=collectSelectedSetSteps(action.subactions);", script)
        self.assertIn("const selectedSteps=action?collectSelectedSetSteps(action.subactions):[];", script)

    def test_deep_nested_reusable_insertion_resolves_group_and_else_targets_recursively(self):
        script = (Path(webapp.__file__).parent / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn("const findNestedStep=(items,id)=>{for(const step of items||[]){if(step.id===id)return step;const found=findNestedStep(step.children,id)||findNestedStep(step.else_children,id);if(found)return found}return null};", script)
        self.assertIn('if(elseId){const parent=findNestedStep(action.subactions,elseId);if(parent?.type==="condition")', script)
        self.assertIn('if(groupId){const parent=findNestedStep(action.subactions,groupId);if(parent&&Array.isArray(parent.children))return parent.children;', script)

    def test_reusable_insertion_regenerates_ids_in_true_and_else_descendants(self):
        script = (Path(webapp.__file__).parent / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn("const regenerateSubactionIds=items=>items.forEach(node=>{", script)
        self.assertIn("if(Array.isArray(node.children))regenerateSubactionIds(node.children);", script)
        self.assertIn("if(Array.isArray(node.else_children))regenerateSubactionIds(node.else_children);", script)
        self.assertIn("const copies=JSON.parse(JSON.stringify(item.subactions));regenerateSubactionIds(copies);", script)


class NativeActionClipboardTests(unittest.TestCase):
    def test_editor_copy_cut_paste_supports_both_item_types_and_nested_ids(self):
        root = Path(webapp.__file__).parent
        page = (root / "web" / "index.html").read_text(encoding="utf-8")
        script = (root / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn('id="actions-paste-trigger"', page)
        self.assertIn('id="actions-paste-subaction"', page)
        self.assertIn('make("button","Copy","secondary")', script)
        self.assertIn('make("button","Cut","secondary")', script)
        self.assertIn('make("button","Paste after","secondary")', script)
        self.assertIn('copyEditorItem("trigger",trigger,a.triggers,index,false)', script)
        self.assertIn('copyEditorItem("subaction",step,items,index,false)', script)
        self.assertIn('copyEditorItem("subaction",step,items,index,true)', script)
        self.assertIn('const pasteEditorItem=', script)
        self.assertIn('if(kind==="trigger")item.id="trigger-"+crypto.randomUUID()', script)
        self.assertIn('if(Array.isArray(node.children))node.children.forEach(visit)', script)
        self.assertIn('if(clip.mode==="cut")state.clipboard=null', script)
        self.assertIn('items.splice(index,0,item)', script)


class NativeActionBulkOrganizationTests(unittest.TestCase):
    def test_bulk_selection_controls_and_operations_cover_triggers_and_nested_steps(self):
        root = Path(webapp.__file__).parent
        page = (root / "web" / "index.html").read_text(encoding="utf-8")
        script = (root / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        for kind in ("trigger", "subaction"):
            for operation in ("select-all", "clear-selection", "move-up-selected", "move-down-selected", "delete-selected"):
                self.assertIn(f'id="actions-{kind}-{operation}"', page)
        self.assertIn('selectedTriggerIds:new Set(),selectedSubactionIds:new Set()', script)
        self.assertIn('const collectIds=', script)
        self.assertIn('const bulkOperate=', script)
        self.assertIn('const bindBulkControls=', script)
        self.assertIn('items.splice(i,1)', script)
        self.assertIn('if(set.has(items[i].id)&&!set.has(items[i-1].id))', script)
        self.assertIn('if(set.has(items[i].id)&&!set.has(items[i+1].id))', script)
        self.assertIn('if(kind==="subaction"&&Array.isArray(item.children))collectIds(item.children,kind,result)', script)
        self.assertIn('state.selectedTriggerIds.clear();state.selectedSubactionIds.clear()', script)
        self.assertIn('markDirty();renderDetail();status("Bulk "+operation', script)

 
class NativeActionGroupDragDropTests(unittest.TestCase):
    def test_group_headers_accept_action_drag_payload_and_rows_expose_drag_handles(self):
        root = Path(webapp.__file__).parent
        script = (root / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn('heading.addEventListener("dragover"', script)
        self.assertIn('heading.addEventListener("drop"', script)
        self.assertIn("handle.draggable=true", script)
        self.assertIn('event.dataTransfer.setData("application/x-native-action-ids",JSON.stringify(ids))', script)
        self.assertIn("const actionDragPayload=event=>", script)
        self.assertIn("const moveActionsToGroup=(ids,targetGroup)=>", script)
        self.assertIn("state.selectedActionIds.has(a.id)?[...state.selectedActionIds]:[a.id]", script)
        self.assertIn("moving.forEach(a=>a.group=group)", script)

 
class NativeActionGroupLifecycleTests(unittest.TestCase):
    def test_group_order_duplication_and_safe_reassignment_are_available(self):
        root = Path(webapp.__file__).parent
        page = (root / "web" / "index.html").read_text(encoding="utf-8")
        script = (root / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn("actions-duplicate-group", page)
        self.assertIn("actions-delete-group", page)
        self.assertIn("const reorderActionGroup=", script)
        self.assertIn("native-action-group-order", script)
        self.assertIn("const duplicateCurrentActionGroup=", script)
        self.assertIn("clone.id=", script)
        self.assertIn("clone.triggers.forEach", script)
        self.assertIn("clone.subactions.forEach(regenerate)", script)
        self.assertIn("const deleteCurrentActionGroup=", script)
        self.assertIn("if(!targets.includes(destination))", script)
        self.assertIn("moving.forEach(a=>a.group=destination)", script)
        self.assertIn("No action definitions were deleted", script)

 
class NativeActionGroupSaveAllTests(unittest.TestCase):
    def test_group_lifecycle_exposes_save_all_for_multi_definition_drafts(self):
        root = Path(webapp.__file__).parent
        page = (root / "web" / "index.html").read_text(encoding="utf-8")
        script = (root / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn("actions-save-all", page)
        self.assertIn("const saveAllDrafts=async()=>", script)
        self.assertIn("JSON.parse(JSON.stringify(state.actions))", script)
        self.assertIn("expected_revision:state.revision", script)
        self.assertIn("state.revision=response.revision", script)
        self.assertIn('status("Saved "+saved+" action definition(s). No action was queued or executed.")', script)

 
class NativeActionGroupImportPreviewApiTests(unittest.TestCase):
    def test_preview_route_and_dashboard_require_explicit_review(self):
        root = Path(webapp.__file__).parent
        page = (root / "web" / "index.html").read_text(encoding="utf-8")
        script = (root / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        source = (root / "webapp.py").read_text(encoding="utf-8")
        self.assertIn("actions-import-preview-summary", page)
        self.assertIn("actions-import-preview-actions", page)
        self.assertIn("actions-import-preview-apply", page)
        self.assertIn("/api/v1/actions/definitions/group/preview", source)
        self.assertIn("preview_group_import", source)
        self.assertIn("const applyActionGroupImport=async()=>", script)
        self.assertIn("pendingActionGroupImport={bundle,preview,conflict,target_group:group}", script)
        self.assertIn("Nothing has been changed yet.", script)


class NativeActionPackageBodyLimitTests(unittest.TestCase):
    def test_import_preview_and_restore_have_separate_bounded_body_limits(self):
        source = (Path(webapp.__file__).parent / "webapp.py").read_text(encoding="utf-8")
        self.assertIn('body_limit = 3 * 1024 * 1024', source)
        self.assertIn('body_limit = 42 * 1024 * 1024', source)
        self.assertIn('"/api/v1/actions/definitions/group/preview"', source)
        self.assertIn('"/api/v1/actions/definitions/restore"', source)


class NativeActionStoreRestorePreviewApiTests(unittest.TestCase):
    def test_preview_route_and_dashboard_gate_restore_behind_preview(self):
        root = Path(webapp.__file__).parent
        source = (root / "webapp.py").read_text(encoding="utf-8")
        page = (root / "web" / "index.html").read_text(encoding="utf-8")
        script = (root / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn('/api/v1/actions/definitions/restore/preview', source)
        self.assertIn('ACTION_DEFINITION_STORE.preview_backup_restore(', source)
        self.assertIn('id="actions-restore-preview"', page)
        self.assertIn('const preview=await api("/api/v1/actions/definitions/restore/preview"', script)
        self.assertIn('const applyActionStoreRestore=async()=>', script)
        self.assertIn('pendingActionStoreRestore={bundle,preview}', script)
        self.assertIn('const result=await api("/api/v1/actions/definitions/restore"', script)
        self.assertLess(script.index('const preview=await api("/api/v1/actions/definitions/restore/preview"'),
                        script.index('const result=await api("/api/v1/actions/definitions/restore"'))


class NativeActionStoreRestoreApiTests(unittest.TestCase):
    def test_restore_route_is_allowlisted_and_dashboard_requires_confirmation(self):
        source = (Path(webapp.__file__).parent / "webapp.py").read_text(encoding="utf-8")
        page = (Path(webapp.__file__).parent / "web" / "index.html").read_text(encoding="utf-8")
        script = (Path(webapp.__file__).parent / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn('"/api/v1/actions/definitions/restore"', source)
        self.assertIn('ACTION_DEFINITION_STORE.restore_backup(', source)
        self.assertIn('id="actions-restore-backup-file"', page)
        self.assertIn('const restoreActionStoreBackup=async file=>', script)
        self.assertIn('This replaces the entire saved action collection.', script)
        self.assertIn('expected_revision:state.revision', script)


class NativeActionGroupRecoveryBackupApiTests(unittest.TestCase):
    def test_backup_endpoint_and_preimport_download_are_wired(self):
        source = (Path(webapp.__file__).parent / "webapp.py").read_text(encoding="utf-8")
        script = (Path(webapp.__file__).parent / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn('/api/v1/actions/definitions/backup', source)
        self.assertIn('ACTION_DEFINITION_STORE.export_backup()', source)
        self.assertIn('backup.revision!==pending.preview.revision', script)
        self.assertIn('native-action-store-backup-before-import-r', script)
        self.assertLess(script.index('const backup=await api("/api/v1/actions/definitions/backup")'),
                        script.index('const result=await api("/api/v1/actions/definitions/group/import"'))


class NativeActionGroupPortabilityApiTests(unittest.TestCase):
    def test_group_export_import_routes_and_dashboard_controls_are_wired(self):
        root = Path(webapp.__file__).parent
        page = (root / "web" / "index.html").read_text(encoding="utf-8")
        script = (root / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        source = (root / "webapp.py").read_text(encoding="utf-8")
        self.assertIn("actions-export-group", page)
        self.assertIn("actions-import-group", page)
        self.assertIn("actions-import-group-conflict", page)
        self.assertIn("exportCurrentActionGroup", script)
        self.assertIn("importActionGroupFile", script)
        self.assertIn("2*1024*1024", script)
        self.assertIn("/api/v1/actions/definitions/group/export", source)
        self.assertIn("/api/v1/actions/definitions/group/import", source)
        self.assertIn('"target_group"', source)
        self.assertIn('"native_action_group_imported"', source)


class NativeActionGroupManagementTests(unittest.TestCase):
    def test_action_list_supports_group_filter_collapse_multiselect_and_bulk_management(self):
        root = Path(webapp.__file__).parent
        page = (root / "web" / "index.html").read_text(encoding="utf-8")
        script = (root / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        for control in ("actions-group-filter", "actions-select-visible", "actions-clear-selection", "actions-enable-selected", "actions-disable-selected", "actions-move-selected-group", "actions-rename-group", "actions-selection-status"):
            self.assertIn(control, page)
        self.assertIn("selectedActionIds:new Set()", script)
        self.assertIn("collapsedActionGroups:new Set()", script)
        self.assertIn("aria-expanded", script)
        self.assertIn("operateSelectedActions", script)
        self.assertIn("renameCurrentActionGroup", script)
        self.assertIn("affected.forEach(a=>a.group=group)", script)


class NativeActionBulkEnableDuplicateTests(unittest.TestCase):
    def test_bulk_enable_disable_duplicate_controls_and_recursive_id_regeneration(self):
        root = Path(webapp.__file__).parent
        page = (root / "web" / "index.html").read_text(encoding="utf-8")
        script = (root / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        for kind in ("trigger", "subaction"):
            for operation in ("enable-selected", "disable-selected", "duplicate-selected"):
                self.assertIn(f'id="actions-{kind}-{operation}"', page)
            self.assertIn(f'byId("actions-{kind}-enable-selected").addEventListener', script)
            self.assertIn(f'byId("actions-{kind}-disable-selected").addEventListener', script)
            self.assertIn(f'byId("actions-{kind}-duplicate-selected").addEventListener', script)
        self.assertIn('else if(operation==="enable"||operation==="disable")', script)
        self.assertIn('item.enabled=operation==="enable"', script)
        self.assertIn('else if(operation==="duplicate")', script)
        self.assertIn('const copy=regenerateClipboardIds(JSON.parse(JSON.stringify(item)),kind)', script)
        self.assertIn('if(kind==="subaction")items.slice().forEach(item=>{if(Array.isArray(item.children))process(item.children)})', script)
        self.assertIn('if(operation==="duplicate"&&!window.confirm(', script)


class NativeActionTriggerTestPreviewApiTests(unittest.TestCase):
    def test_synthetic_trigger_match_route_is_authenticated_and_non_executing(self):
        source = (Path(webapp.__file__).parent / "webapp.py").read_text(encoding="utf-8")
        script = (Path(webapp.__file__).parent / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn('"/api/v1/actions/definitions/trigger-test"', source)
        self.assertIn("NativeActionTriggerRouter._matches(trigger, event)", source)
        self.assertIn('event_type=sample["event_type"]', source)
        self.assertIn('account_id=sample.get("account_id")', source)
        self.assertIn('"account_id" in sample', source)
        route = source[source.index('if self.path == "/api/v1/actions/definitions/trigger-test":'):
                       source.index('if self.path == "/api/v1/actions/native/execute":')]
        self.assertNotIn("submit_native_action", route)
        self.assertNotIn("dispatch_event", route)
        self.assertIn('api("/api/v1/actions/definitions/trigger-test"', script)
        self.assertIn("Test trigger match", script)
        self.assertIn("Synthetic event only; nothing was queued or executed.", script)


class NativeTriggerCatalogueApiTests(unittest.TestCase):
    def test_authenticated_trigger_catalogue_api_and_search_controls_are_present(self):
        root = Path(webapp.__file__).parent
        source = (root / "webapp.py").read_text(encoding="utf-8")
        page = (root / "web" / "index.html").read_text(encoding="utf-8")
        script = (root / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        docker = (root / "Dockerfile").read_text(encoding="utf-8")
        self.assertIn('"/api/v1/actions/definitions/triggers/catalogue"', source)
        self.assertIn("get_trigger_catalogue()", source)
        self.assertIn("from trigger_catalogue import get_trigger_catalogue", source)
        self.assertIn("trigger_catalogue.py", docker)
        self.assertIn('id="actions-trigger-search"', page)
        self.assertIn('id="actions-trigger-category"', page)
        self.assertIn('api("/api/v1/actions/definitions/triggers/catalogue"', script)
        self.assertIn("renderTriggerCatalogue", script)
        self.assertIn('item.status==="configuration_only"', script)


class NativeManualTriggerInvocationTests(unittest.TestCase):
    def test_manual_trigger_endpoint_requires_saved_enabled_manual_trigger(self):
        source = (Path(webapp.__file__).parent / "webapp.py").read_text(encoding="utf-8")
        script = (Path(webapp.__file__).parent / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn('"/api/v1/actions/native/trigger"', source)
        self.assertIn('trigger.get("type") != "manual"', source)
        self.assertIn('trigger.get("enabled") is not True', source)
        self.assertIn('"matched_trigger_types": ["manual"]', source)
        self.assertIn('runtime.submit_native_action_definition(action, context=context)', source)
        self.assertIn('"/api/v1/actions/native/trigger"', script)
        self.assertIn("Invoke manual trigger", script)
        self.assertIn("if(trigger.type!==\"manual\"||state.dirty)return", script)
        route = source[source.index('if self.path == "/api/v1/actions/native/trigger":'):
                       source.index('if self.path == "/api/v1/actions/native/execute":')]
        self.assertNotIn("dispatch_event", route)
        self.assertNotIn("submit_native_action(action_id)", route)


class QueuePolicyRecoveryDiagnosticsTests(unittest.TestCase):
    def test_recovery_status_is_exposed_through_authenticated_dashboard_api(self):
        with patch.object(webapp, "WEB_AUTH_MODE", "lan"), patch.object(webapp, "QUEUE_POLICY_RECOVERY", {"status": "recovery_error", "category": "invalid_json"}):
            captured, body = WaitressWSGIAdapterTests._request("/api/v1/actions/queues/policy-health")
        self.assertTrue(captured["status"].startswith("200 "))
        self.assertEqual(json.loads(body), {"status": "recovery_error", "category": "invalid_json"})

    def test_dashboard_explains_recovery_states_without_exposing_file_paths(self):
        root=Path(__file__).resolve().parents[1]
        html=(root/"web"/"index.html").read_text(encoding="utf-8")
        script=(root/"web"/"assets"/"js"/"app.js").read_text(encoding="utf-8")
        source=(root/"webapp.py").read_text(encoding="utf-8")
        self.assertIn("actions-queue-policy-recovery",html)
        self.assertIn('api("/api/v1/actions/queues/policy-health")',script)
        self.assertIn("unsafe_or_invalid_document",source)
        self.assertIn("storage_unavailable",source)
        self.assertNotIn("QUEUE_POLICY_STORE.path",source)


class QueuePolicyRecoveryResetTests(unittest.TestCase):
    def test_reset_requires_explicit_confirmation_and_recovery_error(self):
        with patch.object(webapp, "WEB_AUTH_MODE", "lan"), patch.object(webapp, "QUEUE_POLICY_RECOVERY", {"status": "recovery_error", "category": "invalid_json"}), patch.object(webapp.QUEUE_POLICY_STORE, "reset", return_value={"schema_version": 1, "queues": []}) as reset:
            captured, body = WaitressWSGIAdapterTests._request("/api/v1/actions/queues/policy-reset", method="POST", headers={"Content-Type": "application/json"}, body=json.dumps({"confirmation": "RESET_SAVED_QUEUE_POLICIES"}).encode())
        self.assertTrue(captured["status"].startswith("200 "))
        self.assertEqual(json.loads(body), {"reset": True, "restart_required": True})
        reset.assert_called_once_with()

    def test_reset_rejects_missing_confirmation_and_healthy_state(self):
        with patch.object(webapp, "WEB_AUTH_MODE", "lan"), patch.object(webapp, "QUEUE_POLICY_RECOVERY", {"status": "recovery_error", "category": "invalid_json"}), patch.object(webapp.QUEUE_POLICY_STORE, "reset") as reset:
            captured, _ = WaitressWSGIAdapterTests._request("/api/v1/actions/queues/policy-reset", method="POST", headers={"Content-Type": "application/json"}, body=b"{}")
        self.assertTrue(captured["status"].startswith("400 "))
        reset.assert_not_called()
        with patch.object(webapp, "WEB_AUTH_MODE", "lan"), patch.object(webapp, "QUEUE_POLICY_RECOVERY", {"status": "healthy", "category": None}), patch.object(webapp.QUEUE_POLICY_STORE, "reset") as reset:
            captured, _ = WaitressWSGIAdapterTests._request("/api/v1/actions/queues/policy-reset", method="POST", headers={"Content-Type": "application/json"}, body=json.dumps({"confirmation": "RESET_SAVED_QUEUE_POLICIES"}).encode())
        self.assertTrue(captured["status"].startswith("409 "))
        reset.assert_not_called()

    def test_dashboard_exposes_confirmed_reset_only_for_recovery_errors(self):
        root=Path(__file__).resolve().parents[1]
        html=(root/"web"/"index.html").read_text(encoding="utf-8")
        script=(root/"web"/"assets"/"js"/"app.js").read_text(encoding="utf-8")
        self.assertIn('id="actions-queue-policy-reset"',html)
        self.assertIn('api("/api/v1/actions/queues/policy-reset"',script)
        self.assertIn('recovery.status!=="recovery_error"',script)
        self.assertIn("restart_required",script)


class QueuePolicyPersistenceConsistencyTests(unittest.TestCase):
    def test_failed_policy_persistence_rolls_live_scheduler_back(self):
        source=(Path(__file__).resolve().parents[1]/"webapp.py").read_text(encoding="utf-8")
        start=source.index('if self.path == "/api/v1/actions/queues/configure":')
        end=source.index('if self.path == "/api/v1/actions/pending/cancel":',start)
        route=source[start:end]
        persist=route.index("QUEUE_POLICY_STORE.save(")
        rollback=route.index("runtime.native_action_service.scheduler.configure(",persist)
        self.assertLess(persist,rollback)
        self.assertIn('action_capacity_percent=current["action_capacity_percent"]',route[rollback:])
        self.assertIn('action_worker_percent=current["action_worker_percent"]',route[rollback:])
        self.assertIn('"live_persistence_mismatch"',route[rollback:])
        self.assertIn('"recovery_required": True',route[rollback:])

    def test_policy_update_returns_failure_after_successful_live_rollback(self):
        source=(Path(__file__).resolve().parents[1]/"webapp.py").read_text(encoding="utf-8")
        start=source.index('if self.path == "/api/v1/actions/queues/configure":')
        end=source.index('if self.path == "/api/v1/actions/pending/cancel":',start)
        route=source[start:end]
        self.assertIn("the previous live policy was restored",route)
        self.assertIn("Queue policy persistence failed and live scheduler rollback was unsuccessful.",source)


class QueuePolicyLiveReconciliationTests(unittest.TestCase):
    def test_reconciliation_endpoint_requires_live_mismatch_and_exact_confirmation(self):
        source=(Path(webapp.__file__).parent/"webapp.py").read_text(encoding="utf-8")
        self.assertIn('"/api/v1/actions/queues/policy-reconcile"',source)
        self.assertIn('"RECONCILE_SAVED_QUEUE_POLICIES"',source)
        self.assertIn('recovery.get("category") != "live_persistence_mismatch"',source)
        self.assertIn("scheduler.configure_many(list(saved_by_id.values()))",source)
        self.assertIn("saved_by_id.update(recovery_target)",source)
        self.assertIn("QUEUE_POLICY_RECOVERY_TARGET[queue_id]",source)
        self.assertIn("Reconcile the saved queue policy before making further changes.",source)
        self.assertIn('native_action_queue_policy_reconciled',source)

    def test_dashboard_only_offers_reconciliation_for_live_mismatch(self):
        root=Path(__file__).resolve().parents[1]/"web"
        html=(root/"index.html").read_text(encoding="utf-8")
        script=(root/"assets"/"js"/"app.js").read_text(encoding="utf-8")
        self.assertIn('id="actions-queue-policy-reconcile"',html)
        self.assertIn('reconcileButton.hidden=recovery.status!=="recovery_error"||recovery.category!=="live_persistence_mismatch"',script)
        self.assertIn('api("/api/v1/actions/queues/policy-reconcile"',script)
        self.assertIn("Every affected queue must be idle",script)


class QueuePolicyDriftDetectionTests(unittest.TestCase):
    def test_default_live_queues_without_saved_policy_are_not_drift(self):
        live=[{"id":"default","capacity":100,"workers":1,"action_capacity_percent":25,"action_worker_percent":50}]
        self.assertEqual(webapp._queue_policy_drift([],live),[])

    def test_saved_and_live_policy_mismatch_reports_only_changed_fields(self):
        saved=[{"id":"default","capacity":100,"workers":1,"action_capacity_percent":25,"action_worker_percent":50}]
        live=[{"id":"default","capacity":100,"workers":1,"action_capacity_percent":40,"action_worker_percent":50}]
        self.assertEqual(webapp._queue_policy_drift(saved,live),[{
            "queue_id":"default","kind":"saved_live_mismatch","fields":["action_capacity_percent"],
        }])

    def test_saved_missing_live_and_non_default_live_missing_saved_are_reported(self):
        saved=[{"id":"alerts","capacity":20,"workers":2,"action_capacity_percent":30,"action_worker_percent":40}]
        live=[
            {"id":"default","capacity":100,"workers":1,"action_capacity_percent":25,"action_worker_percent":50},
            {"id":"custom","capacity":200,"workers":2,"action_capacity_percent":25,"action_worker_percent":50},
        ]
        drift=webapp._queue_policy_drift(saved,live)
        self.assertEqual([item["kind"] for item in drift],["saved_queue_missing_live","live_policy_not_saved"])
        self.assertEqual([item["queue_id"] for item in drift],["alerts","custom"])

    def test_policy_drift_diagnostics_cover_bounded_saved_and_live_queue_sets(self):
        saved=[{"id":f"q{index}","capacity":20,"workers":2,"action_capacity_percent":30,"action_worker_percent":40} for index in range(70)]
        self.assertEqual(len(webapp._queue_policy_drift(saved,[])),64)

    def test_policy_health_endpoint_computes_drift_without_mutating_recovery_state(self):
        source=(Path(webapp.__file__).parent/"webapp.py").read_text(encoding="utf-8")
        start=source.index('elif self.path == "/api/v1/actions/queues/policy-health":')
        end=source.index('elif urlsplit(self.path).path == "/api/v1/actions/history":',start)
        route=source[start:end]
        self.assertIn("QUEUE_POLICY_STORE.snapshot()",route)
        self.assertIn("_queue_policy_drift(saved, live)",route)
        self.assertIn('"drift_status"',route)
        self.assertIn('"drift_checked_at"',route)


class QueuePolicyDriftRepairTests(unittest.TestCase):
    def test_explicit_repair_endpoints_require_exact_confirmation_and_detected_drift(self):
        source=(Path(webapp.__file__).parent/"webapp.py").read_text(encoding="utf-8")
        self.assertIn('"/api/v1/actions/queues/policy-apply-saved"',source)
        self.assertIn('"/api/v1/actions/queues/policy-adopt-live"',source)
        apply_start=source.index('if self.path == "/api/v1/actions/queues/policy-apply-saved":')
        adopt_start=source.index('if self.path == "/api/v1/actions/queues/policy-adopt-live":')
        reconcile_start=source.index('if self.path == "/api/v1/actions/queues/policy-reconcile":')
        apply_route=source[apply_start:adopt_start]
        adopt_route=source[adopt_start:reconcile_start]
        self.assertIn('"APPLY_SAVED_QUEUE_POLICIES"',apply_route)
        self.assertIn('_queue_policy_drift(saved, live)',apply_route)
        self.assertIn('scheduler.configure_many(policies)',apply_route)
        self.assertIn('"ADOPT_LIVE_QUEUE_POLICIES"',adopt_route)
        self.assertIn('_queue_policy_drift(saved, live)',adopt_route)
        self.assertIn('QUEUE_POLICY_STORE.replace_all(policies)',adopt_route)
        self.assertIn('with QUEUE_POLICY_LOCK:',apply_route)
        self.assertIn('with QUEUE_POLICY_LOCK:',adopt_route)

    def test_queue_policy_mutations_are_serialized_and_repair_buttons_are_gated(self):
        source=(Path(webapp.__file__).parent/"webapp.py").read_text(encoding="utf-8")
        start=source.index('if self.path == "/api/v1/actions/queues/configure":')
        end=source.index('if self.path == "/api/v1/actions/pending/cancel":',start)
        self.assertIn("with QUEUE_POLICY_LOCK:",source[start:end])
        root=Path(webapp.__file__).parent/"web"
        html=(root/"index.html").read_text(encoding="utf-8")
        script=(root/"assets"/"js"/"app.js").read_text(encoding="utf-8")
        self.assertIn('id="actions-queue-policy-apply-saved"',html)
        self.assertIn('id="actions-queue-policy-adopt-live"',html)
        self.assertIn('applySavedButton.hidden=!canRepair',script)
        self.assertIn('adoptLiveButton.hidden=!canRepair',script)
        self.assertIn('Make SAVED policies authoritative?',script)
        self.assertIn('Make LIVE policies authoritative?',script)

    def test_store_replacement_writes_parseable_json_with_restrictive_permissions(self):
        source=(Path(webapp.__file__).parent/"queue_policy_store.py").read_text(encoding="utf-8")
        start=source.index("    def replace_all(")
        end=source.index("    def save(",start)
        method=source[start:end]
        self.assertIn('handle.write("\\n")',method)
        self.assertIn("os.fchmod(handle.fileno(), 0o600)",method)
        self.assertIn("os.replace(tmp, self.path)",method)


class QueuePolicyRepairPreviewTests(unittest.TestCase):
    def test_saved_to_runtime_preview_lists_exact_fields_and_busy_queues(self):
        saved=[{"id":"alerts","capacity":200,"workers":4,"action_capacity_percent":35,"action_worker_percent":60}]
        live=[{"id":"alerts","capacity":100,"workers":2,"action_capacity_percent":25,"action_worker_percent":50,"pending":2,"running":1,"paused":True}]
        preview=webapp._queue_policy_repair_preview(saved,live,"saved_to_runtime")
        self.assertEqual(preview["change_count"],1)
        self.assertEqual(preview["changes"][0]["operation"],"update")
        self.assertEqual([item["field"] for item in preview["changes"][0]["fields"]],[
            "capacity","workers","action_capacity_percent","action_worker_percent",
        ])
        self.assertEqual(preview["blocked_queue_ids"],["alerts"])
        self.assertTrue(preview["changes"][0]["paused"])
        self.assertTrue(preview["requires_idle_queues"])

    def test_saved_to_runtime_preview_includes_new_and_default_reset_queues(self):
        saved=[{"id":"new-queue","capacity":150,"workers":3,"action_capacity_percent":30,"action_worker_percent":55}]
        live=[{"id":"custom","capacity":200,"workers":2,"action_capacity_percent":30,"action_worker_percent":50,"pending":0,"running":0,"paused":False}]
        preview=webapp._queue_policy_repair_preview(saved,live,"saved_to_runtime")
        by_id={item["queue_id"]:item for item in preview["changes"]}
        self.assertEqual(by_id["new-queue"]["operation"],"create")
        self.assertEqual(by_id["custom"]["operation"],"reset_to_defaults")
        self.assertEqual(preview["blocked_queue_ids"],[])

    def test_live_to_saved_preview_includes_updates_and_stale_saved_policy_removal(self):
        saved=[
            {"id":"alerts","capacity":100,"workers":2,"action_capacity_percent":25,"action_worker_percent":50},
            {"id":"removed","capacity":40,"workers":1,"action_capacity_percent":20,"action_worker_percent":30},
        ]
        live=[{"id":"alerts","capacity":200,"workers":4,"action_capacity_percent":35,"action_worker_percent":60,"pending":1,"running":2,"paused":True}]
        preview=webapp._queue_policy_repair_preview(saved,live,"live_to_saved")
        by_id={item["queue_id"]:item for item in preview["changes"]}
        self.assertEqual(by_id["alerts"]["operation"],"update_saved_policy")
        self.assertEqual(by_id["removed"]["operation"],"remove_saved_policy")
        self.assertFalse(preview["requires_idle_queues"])
        self.assertEqual(preview["blocked_queue_ids"],[])

    def test_preview_id_is_bound_to_direction_and_exact_policy_snapshots(self):
        saved=[{"id":"default","capacity":100,"workers":1,"action_capacity_percent":25,"action_worker_percent":50}]
        live=[{"id":"default","capacity":100,"workers":1,"action_capacity_percent":40,"action_worker_percent":50,"pending":0,"running":0,"paused":False}]
        preview_id=webapp._queue_policy_preview_id(saved,live,"saved_to_runtime")
        self.assertEqual(len(preview_id),64)
        self.assertNotEqual(preview_id,webapp._queue_policy_preview_id(saved,live,"live_to_saved"))
        changed=[dict(live[0],action_worker_percent=60)]
        self.assertNotEqual(preview_id,webapp._queue_policy_preview_id(saved,changed,"saved_to_runtime"))
        busy_live=[dict(live[0],pending=5,running=2,paused=True)]
        self.assertEqual(preview_id,webapp._queue_policy_preview_id(saved,busy_live,"saved_to_runtime"))

    def test_preview_endpoint_and_repairs_are_bound_to_preview_id(self):
        source=(Path(webapp.__file__).parent/"webapp.py").read_text(encoding="utf-8")
        preview_start=source.index('elif urlsplit(self.path).path == "/api/v1/actions/queues/policy-preview":')
        history_start=source.index('elif urlsplit(self.path).path == "/api/v1/actions/history":',preview_start)
        preview_route=source[preview_start:history_start]
        self.assertIn("_queue_policy_repair_preview(saved, live, direction)",preview_route)
        self.assertIn('"preview_id": _queue_policy_preview_id(saved, live, direction)',preview_route)
        apply_start=source.index('if self.path == "/api/v1/actions/queues/policy-apply-saved":')
        adopt_start=source.index('if self.path == "/api/v1/actions/queues/policy-adopt-live":')
        reconcile_start=source.index('if self.path == "/api/v1/actions/queues/policy-reconcile":')
        apply_route=source[apply_start:adopt_start]
        adopt_route=source[adopt_start:reconcile_start]
        self.assertIn('payload["preview_id"]',apply_route)
        self.assertIn('secrets.compare_digest',apply_route)
        self.assertIn('payload["preview_id"]',adopt_route)
        self.assertIn('secrets.compare_digest',adopt_route)

    def test_dashboard_previews_exact_changes_before_posting_confirmation(self):
        root=Path(webapp.__file__).parent/"web"
        script=(root/"assets"/"js"/"app.js").read_text(encoding="utf-8")
        self.assertIn('policy-preview?direction=saved_to_runtime',script)
        self.assertIn('policy-preview?direction=live_to_saved',script)
        self.assertIn('Preview — make SAVED policies authoritative?',script)
        self.assertIn('Preview — make LIVE policies authoritative?',script)
        self.assertIn('preview_id:result.preview_id',script)


class QueuePolicyRepairWorkflowIntegrationTests(unittest.TestCase):
    def setUp(self):
        import time
        from types import SimpleNamespace
        from action_queue import ActionQueueScheduler
        from queue_policy_store import QueuePolicyStore

        self._time = time
        self.temp = tempfile.TemporaryDirectory()
        self.scheduler = ActionQueueScheduler(default_capacity=100, default_workers=1)
        self.store = QueuePolicyStore(Path(self.temp.name) / "queue-policies.json")
        self.runtime = SimpleNamespace(
            native_action_service=SimpleNamespace(
                scheduler=self.scheduler,
                snapshot=lambda: self.scheduler.snapshot(),
            )
        )
        self.stack = []
        for target, attribute, value in (
            (webapp, "QUEUE_POLICY_STORE", self.store),
            (webapp, "RUNTIME", self.runtime),
            (webapp, "WEB_AUTH_MODE", "lan"),
        ):
            manager = patch.object(target, attribute, value)
            manager.start()
            self.stack.append(manager)
        recovery = patch.dict(webapp.QUEUE_POLICY_RECOVERY, {"status": "healthy", "category": None})
        recovery.start()
        self.stack.append(recovery)
        audit = patch("webapp.append_audit_event")
        audit.start()
        self.stack.append(audit)
        self.release_job = threading.Event()
        self.addCleanup(self._cleanup)

    def _cleanup(self):
        self.release_job.set()
        self.scheduler.shutdown(cancel_pending=True, wait=True, timeout=3)
        for manager in reversed(self.stack):
            manager.stop()
        self.temp.cleanup()

    @staticmethod
    def _policy(queue_id="default", capacity=100, workers=1, capacity_share=25, worker_share=50):
        return {
            "id": queue_id,
            "capacity": capacity,
            "workers": workers,
            "action_capacity_percent": capacity_share,
            "action_worker_percent": worker_share,
        }

    def _preview(self, direction):
        captured, body = WaitressWSGIAdapterTests._request(
            "/api/v1/actions/queues/policy-preview?direction=" + direction,
        )
        self.assertTrue(captured["status"].startswith("200 "), body.decode("utf-8"))
        return json.loads(body)

    def _repair(self, path, confirmation, preview_id):
        payload = json.dumps({"confirmation": confirmation, "preview_id": preview_id}).encode("utf-8")
        return WaitressWSGIAdapterTests._request(
            path,
            method="POST",
            headers={"Content-Type": "application/json"},
            body=payload,
        )

    def test_apply_saved_preview_and_repair_use_real_scheduler_and_store(self):
        self.store.save(self._policy(capacity=240, workers=3, capacity_share=40, worker_share=65))
        before_saved = self.store.snapshot()
        preview = self._preview("saved_to_runtime")
        self.assertEqual(preview["drift_status"], "detected")
        self.assertEqual(preview["preview"]["changes"][0]["fields"][0]["after"], 240)

        captured, body = self._repair(
            "/api/v1/actions/queues/policy-apply-saved",
            "APPLY_SAVED_QUEUE_POLICIES",
            preview["preview_id"],
        )
        self.assertTrue(captured["status"].startswith("200 "), body.decode("utf-8"))
        self.assertEqual(self.scheduler.snapshot()["queues"][0]["capacity"], 240)
        self.assertEqual(self.scheduler.snapshot()["queues"][0]["workers"], 3)
        self.assertEqual(self.store.snapshot(), before_saved)

    def test_stale_preview_is_rejected_after_saved_policy_changes(self):
        self.store.save(self._policy(capacity=220))
        preview = self._preview("saved_to_runtime")
        self.store.save(self._policy(capacity=260))

        captured, body = self._repair(
            "/api/v1/actions/queues/policy-apply-saved",
            "APPLY_SAVED_QUEUE_POLICIES",
            preview["preview_id"],
        )
        self.assertTrue(captured["status"].startswith("409 "), body.decode("utf-8"))
        self.assertEqual(self.scheduler.snapshot()["queues"][0]["capacity"], 100)
        self.assertEqual(self.store.snapshot()["queues"][0]["capacity"], 260)

    def test_live_policy_change_after_adopt_preview_is_rejected_without_store_mutation(self):
        self.store.save(self._policy(capacity=100))
        self.scheduler.configure("default", capacity=180, workers=2)
        preview = self._preview("live_to_saved")
        self.scheduler.configure("default", capacity=200, workers=3)

        captured, body = self._repair(
            "/api/v1/actions/queues/policy-adopt-live",
            "ADOPT_LIVE_QUEUE_POLICIES",
            preview["preview_id"],
        )
        self.assertTrue(captured["status"].startswith("409 "), body.decode("utf-8"))
        self.assertEqual(self.store.snapshot()["queues"], [self._policy(capacity=100)])
        self.assertEqual(self.scheduler.snapshot()["queues"][0]["capacity"], 200)
        self.assertEqual(self.scheduler.snapshot()["queues"][0]["workers"], 3)

    def test_busy_queue_preview_is_informational_and_scheduler_rejects_repair_atomically(self):
        self.store.save(self._policy(capacity=300))
        started = threading.Event()

        def runner(cancelled):
            started.set()
            self.release_job.wait(3)

        self.scheduler.submit("blocking-test", runner)
        self.assertTrue(started.wait(2), "scheduler worker did not start test job")
        deadline = self._time.monotonic() + 2
        while self.scheduler.snapshot()["queues"][0]["running"] != 1 and self._time.monotonic() < deadline:
            self._time.sleep(0.01)
        self.assertEqual(self.scheduler.snapshot()["queues"][0]["running"], 1)

        preview = self._preview("saved_to_runtime")
        self.assertEqual(preview["preview"]["blocked_queue_ids"], ["default"])
        captured, body = self._repair(
            "/api/v1/actions/queues/policy-apply-saved",
            "APPLY_SAVED_QUEUE_POLICIES",
            preview["preview_id"],
        )
        self.assertTrue(captured["status"].startswith("409 "), body.decode("utf-8"))
        self.assertEqual(self.scheduler.snapshot()["queues"][0]["capacity"], 100)
        self.assertEqual(self.scheduler.snapshot()["queues"][0]["running"], 1)

    def test_adopt_live_preview_persists_scheduler_policy_without_mutating_runtime(self):
        self.store.save(self._policy(capacity=100))
        self.scheduler.configure(
            "default", capacity=180, workers=2,
            action_capacity_percent=35, action_worker_percent=60,
        )
        live_before = self.scheduler.snapshot()
        preview = self._preview("live_to_saved")
        self.assertEqual(preview["drift_status"], "detected")

        captured, body = self._repair(
            "/api/v1/actions/queues/policy-adopt-live",
            "ADOPT_LIVE_QUEUE_POLICIES",
            preview["preview_id"],
        )
        self.assertTrue(captured["status"].startswith("200 "), body.decode("utf-8"))
        self.assertEqual(self.store.snapshot()["queues"], [self._policy(
            capacity=180, workers=2, capacity_share=35, worker_share=60,
        )])
        self.assertEqual(self.scheduler.snapshot(), live_before)


class InterruptedInvocationRecoveryApiTests(unittest.TestCase):
    def test_authenticated_diagnostics_and_acknowledgement_never_replay(self):
        with tempfile.TemporaryDirectory() as directory:
            journal = webapp.ActionInvocationJournal(Path(directory) / "invocations.json")
            journal.record("job-interrupted", "action-safe", "default", "pending")
            journal = webapp.ActionInvocationJournal(Path(directory) / "invocations.json")
            headers = {"Content-Type": "application/json"}
            with patch.object(webapp, "WEB_AUTH_MODE", "lan"), patch.object(webapp, "ACTION_INVOCATION_JOURNAL", journal), patch.object(webapp, "append_audit_event"):
                captured, body = WaitressWSGIAdapterTests._request(
                    "/api/v1/actions/invocations", headers=headers)
                self.assertTrue(captured["status"].startswith("200 "))
                payload = json.loads(body)
                self.assertEqual(payload["interrupted_count"], 1)
                self.assertEqual(payload["unacknowledged_count"], 1)
                self.assertFalse(payload["replayed"])
                captured, body = WaitressWSGIAdapterTests._request(
                    "/api/v1/actions/invocations/acknowledge", method="POST",
                    headers=headers,
                    body=json.dumps({"confirmation": "ACKNOWLEDGE_INTERRUPTED_INVOCATIONS",
                                     "job_ids": ["job-interrupted"]}).encode())
                self.assertTrue(captured["status"].startswith("200 "))
                self.assertFalse(json.loads(body)["replayed"])
                captured, body = WaitressWSGIAdapterTests._request(
                    "/api/v1/actions/invocations", headers=headers)
                payload = json.loads(body)
                self.assertEqual(payload["unacknowledged_count"], 0)
                self.assertEqual(payload["records"][0]["status"], "interrupted")
                self.assertTrue(payload["records"][0]["acknowledged_at"])

    def test_acknowledgement_requires_exact_confirmation_and_interrupted_ids(self):
        with tempfile.TemporaryDirectory() as directory:
            journal = webapp.ActionInvocationJournal(Path(directory) / "invocations.json")
            journal.record("job-pending", "action-safe", "default", "pending")
            headers = {"Content-Type": "application/json"}
            with patch.object(webapp, "WEB_AUTH_MODE", "lan"), patch.object(webapp, "ACTION_INVOCATION_JOURNAL", journal):
                captured, body = WaitressWSGIAdapterTests._request(
                    "/api/v1/actions/invocations/acknowledge", method="POST",
                    headers=headers,
                    body=json.dumps({"confirmation": "wrong", "job_ids": ["job-pending"]}).encode())
                self.assertTrue(captured["status"].startswith("400 "))
                captured, body = WaitressWSGIAdapterTests._request(
                    "/api/v1/actions/invocations/acknowledge", method="POST",
                    headers=headers,
                    body=json.dumps({"confirmation": "ACKNOWLEDGE_INTERRUPTED_INVOCATIONS",
                                     "job_ids": ["job-pending"]}).encode())
                self.assertTrue(captured["status"].startswith("409 "))

    def test_unavailable_journal_diagnostics_distinguish_storage_failure(self):
        journal = webapp.UnavailableActionInvocationJournal("storage_unavailable")
        headers = {"Content-Type": "application/json"}
        with patch.object(webapp, "WEB_AUTH_MODE", "lan"), patch.object(webapp, "ACTION_INVOCATION_JOURNAL", journal):
            captured, body = WaitressWSGIAdapterTests._request(
                "/api/v1/actions/invocations", headers=headers)
            self.assertTrue(captured["status"].startswith("200 "))
            payload = json.loads(body)
            self.assertEqual(payload["status"], "unavailable")
            self.assertEqual(payload["category"], "storage_unavailable")
            self.assertEqual(payload["recovery"]["status"], "unavailable")
            self.assertFalse(payload["replayed"])
            self.assertEqual(payload["records"], [])
            self.assertEqual(payload["evidence"]["status"], "not_attempted")

    def test_dashboard_exposes_review_only_recovery_controls(self):
        root = Path(__file__).resolve().parents[1]
        html = (root / "web" / "index.html").read_text(encoding="utf-8")
        script = (root / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        source = (root / "webapp.py").read_text(encoding="utf-8")
        service = (root / "action_service.py").read_text(encoding="utf-8")
        self.assertIn('"invocation_journal_enabled"', service)
        self.assertIn('"invocation_journal_degraded"', service)
        self.assertIn("UnavailableActionInvocationJournal", source)
        self.assertIn("inspect_interrupted_restore_temps(DATA_DIR)", source)
        self.assertIn('recovery_artifacts=recovery_artifacts', source)
        self.assertIn('candidate_artifacts=inspect_interrupted_candidate_temps(DATA_DIR / "journal-recovery")', source)
        self.assertIn('id="actions-invocations-refresh"', html)
        self.assertIn('id="actions-invocations-acknowledge"', html)
        self.assertIn('id="actions-invocations-create-candidate"', html)
        self.assertIn('id="actions-invocations-restore-preview"', html)
        self.assertIn('api("/api/v1/actions/invocations/restore-candidate"', script)
        self.assertIn('"/api/v1/actions/invocations/restore-candidate-from-backup"', source)
        self.assertIn('CREATE_CANDIDATE_FROM_VERIFIED_BACKUP', source)
        self.assertIn('api("/api/v1/actions/invocations/restore-candidate-from-backup"', script)
        self.assertIn('item.checksum_status==="verified"', script)
        self.assertIn('journal-candidate-created', script)
        self.assertIn('api("/api/v1/actions/invocations/restore-preview?', script)
        self.assertIn('api("/api/v1/actions/invocations/restore"', script)
        self.assertIn('api("/api/v1/actions/invocations")', script)
        self.assertIn('recovery.orphaned_restore_temps', script)
        self.assertIn('recovery.orphaned_candidate_temps', script)
        self.assertIn('data.recovery?.orphaned_candidate_temps', script)
        self.assertIn("Abandoned repair-candidate temporary files detected", script)
        self.assertIn("They are not valid repair candidates", script)
        self.assertIn("never rename them to a .candidate filename", script)
        self.assertIn("Interrupted journal-restore temporary files detected", script)
        self.assertIn("The inventory is capped at 16 entries; additional matching files may exist.", script)
        self.assertIn("These files are unverified restore remnants, not active journals", script)
        self.assertIn("They are unverified and are not active journals", script)
        self.assertIn('api("/api/v1/actions/invocations/acknowledge"', script)
        self.assertIn('"ACKNOWLEDGE_INTERRUPTED_INVOCATIONS"', source)
        self.assertIn('"replayed": False', source)
        self.assertNotIn("retry_failed", source[source.index('if self.path == "/api/v1/actions/invocations/acknowledge":'):source.index('if self.path == "/api/v1/actions/pending/cancel":')])


class JournalEvidenceDiagnosticsApiTests(unittest.TestCase):
    def test_unavailable_diagnostics_include_only_safe_evidence_metadata(self):
        evidence = {
            "status": "preserved",
            "filename": "native_action_invocations-test.evidence",
            "size_bytes": 42,
            "sha256": "a" * 64,
            "source_unchanged": True,
        }
        journal = webapp.UnavailableActionInvocationJournal("unsafe_or_invalid_document", evidence)
        headers = {"Content-Type": "application/json"}
        with patch.object(webapp, "WEB_AUTH_MODE", "lan"), patch.object(webapp, "ACTION_INVOCATION_JOURNAL", journal):
            captured, body = WaitressWSGIAdapterTests._request(
                "/api/v1/actions/invocations", headers=headers)
            self.assertTrue(captured["status"].startswith("200 "))
            payload = json.loads(body)
            self.assertEqual(payload["evidence"], evidence)
            self.assertEqual(payload["records"], [])
            self.assertFalse(payload["replayed"])


class InvocationJournalRestoreApiTests(unittest.TestCase):
    def test_preview_and_confirmed_restore_require_exact_preview_and_restart(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            active = root / "native_action_invocations.json"
            active.write_text("invalid journal")
            candidate = root / "candidate.json"
            candidate.write_text(json.dumps({
                "schema_version": 1, "revision": 3,
                "records": [{
                    "job_id": "job-pending", "action_id": "action-a", "queue_id": "default",
                    "status": "pending", "created_at": "2026-12-23T10:00:00Z",
                    "updated_at": "2026-12-23T10:00:00Z",
                }],
            }))
            evidence = webapp.preserve_corrupt_journal_evidence(candidate)
            journal = webapp.UnavailableActionInvocationJournal(
                "unsafe_or_invalid_document", evidence)
            headers = {"Content-Type": "application/json"}
            runtime = Mock()
            runtime.snapshot.return_value = {"running": False}
            runtime.native_action_service.scheduler.is_stopped = True
            runtime.native_action_service.scheduler._invocation_journal = journal
            runtime.native_action_service.scheduler.lifecycle_snapshot.return_value = {
                "pending_jobs": 0, "running_jobs": 0, "workers_alive": 0,
            }
            patches = (
                patch.object(webapp, "WEB_AUTH_MODE", "lan"),
                patch.object(webapp, "DATA_DIR", root),
                patch.object(webapp, "ACTION_INVOCATION_JOURNAL", journal),
                patch.object(webapp, "RUNTIME", runtime),
                patch.object(webapp, "append_audit_event"),
            )
            with patches[0], patches[1], patches[2], patches[3], patches[4]:
                candidate_payload = {"confirmation": "CREATE_JOURNAL_REPAIR_CANDIDATE",
                                     "filename": evidence["filename"]}
                captured, body = WaitressWSGIAdapterTests._request(
                    "/api/v1/actions/invocations/restore-candidate", method="POST",
                    headers=headers, body=json.dumps(candidate_payload).encode())
                self.assertTrue(captured["status"].startswith("201 "), body.decode())
                candidate_filename = json.loads(body)["filename"]
                path = "/api/v1/actions/invocations/restore-preview?filename=" + candidate_filename
                captured, body = WaitressWSGIAdapterTests._request(path, headers=headers)
                self.assertTrue(captured["status"].startswith("200 "), body.decode())
                preview = json.loads(body)["preview"]
                payload = {
                    "confirmation": "RESTORE_VALIDATED_INVOCATION_JOURNAL",
                    "filename": candidate_filename,
                    "preview_id": preview["preview_id"],
                }
                captured, body = WaitressWSGIAdapterTests._request(
                    "/api/v1/actions/invocations/restore", method="POST",
                    headers=headers, body=json.dumps(payload).encode())
                self.assertTrue(captured["status"].startswith("200 "), body.decode())
                result = json.loads(body)
                self.assertTrue(result["restart_required"])
                self.assertFalse(result["replayed"])
                self.assertIsNotNone(result["active_backup"])
                backup_path = root / "journal-recovery" / result["active_backup"]["filename"]
                self.assertEqual(backup_path.read_bytes(), b"invalid journal")
                restored = json.loads(active.read_text())
                self.assertEqual(restored["records"][0]["status"], "interrupted")
                self.assertIs(webapp.ACTION_INVOCATION_JOURNAL, journal)
                runtime.stop.assert_called_once()
                self.assertEqual((root / "journal-recovery" / evidence["filename"]).read_bytes(), json.dumps({
                    "schema_version": 1, "revision": 3,
                    "records": [{
                        "job_id": "job-pending", "action_id": "action-a", "queue_id": "default",
                        "status": "pending", "created_at": "2026-12-23T10:00:00Z",
                        "updated_at": "2026-12-23T10:00:00Z",
                    }],
                }).encode())

    def test_verified_pre_restore_backup_can_be_selected_as_repair_candidate(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            recovery = root / "journal-recovery"
            recovery.mkdir(mode=0o700)
            active = root / "native_action_invocations.json"
            active.write_text("invalid journal")
            evidence = webapp.preserve_corrupt_journal_evidence(active)
            journal = webapp.UnavailableActionInvocationJournal("unsafe_or_invalid_document", evidence)
            payload_bytes = json.dumps({"schema_version": 1, "revision": 4, "records": []},
                                       separators=(",", ":")).encode()
            digest = hashlib.sha256(payload_bytes).hexdigest()
            backup_name = f"native_action_invocations-pre-restore-test-{digest}.evidence"
            backup = recovery / backup_name
            backup.write_bytes(payload_bytes)
            backup.chmod(0o600)
            headers = {"Content-Type": "application/json"}
            request_payload = {"confirmation": "CREATE_CANDIDATE_FROM_VERIFIED_BACKUP",
                               "filename": backup_name, "sha256": digest}
            with patch.object(webapp, "WEB_AUTH_MODE", "lan"), \
                 patch.object(webapp, "DATA_DIR", root), \
                 patch.object(webapp, "ACTION_INVOCATION_JOURNAL", journal), \
                 patch.object(webapp, "append_audit_event"):
                captured, body = WaitressWSGIAdapterTests._request(
                    "/api/v1/actions/invocations/restore-candidate-from-backup",
                    method="POST", headers=headers, body=json.dumps(request_payload).encode())
            self.assertTrue(captured["status"].startswith("201 "), body.decode())
            result = json.loads(body)
            candidate = recovery / result["filename"]
            self.assertEqual(candidate.read_bytes(), payload_bytes)
            self.assertEqual(backup.read_bytes(), payload_bytes)
            self.assertEqual(result["sha256"], digest)

    def test_verified_backup_endpoint_rejects_mismatched_digest_without_copy(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            recovery = root / "journal-recovery"
            recovery.mkdir(mode=0o700)
            active = root / "native_action_invocations.json"
            active.write_text("invalid journal")
            evidence = webapp.preserve_corrupt_journal_evidence(active)
            journal = webapp.UnavailableActionInvocationJournal("unsafe_or_invalid_document", evidence)
            payload_bytes = b"not the recorded bytes"
            recorded = hashlib.sha256(b"original bytes").hexdigest()
            backup_name = f"native_action_invocations-pre-restore-test-{recorded}.evidence"
            backup = recovery / backup_name
            backup.write_bytes(payload_bytes)
            backup.chmod(0o600)
            headers = {"Content-Type": "application/json"}
            request_payload = {"confirmation": "CREATE_CANDIDATE_FROM_VERIFIED_BACKUP",
                               "filename": backup_name, "sha256": hashlib.sha256(payload_bytes).hexdigest()}
            with patch.object(webapp, "WEB_AUTH_MODE", "lan"), \
                 patch.object(webapp, "DATA_DIR", root), \
                 patch.object(webapp, "ACTION_INVOCATION_JOURNAL", journal), \
                 patch.object(webapp, "append_audit_event"):
                captured, body = WaitressWSGIAdapterTests._request(
                    "/api/v1/actions/invocations/restore-candidate-from-backup",
                    method="POST", headers=headers, body=json.dumps(request_payload).encode())
            self.assertTrue(captured["status"].startswith("409 "), body.decode())
            self.assertEqual(backup.read_bytes(), payload_bytes)
            self.assertEqual(list(recovery.glob("*.candidate")), [])

    def test_restore_api_reports_retained_temp_when_cleanup_fails(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            active = root / "native_action_invocations.json"
            active.write_text("invalid journal")
            source = root / "candidate-source.json"
            source.write_text(json.dumps({"schema_version": 1, "revision": 0, "records": []}))
            evidence = webapp.preserve_corrupt_journal_evidence(source)
            journal = webapp.UnavailableActionInvocationJournal("unsafe_or_invalid_document", evidence)
            candidate = webapp.create_journal_restore_candidate(root, evidence["filename"])
            preview = webapp.journal_restore_preview(root, active, candidate["filename"])
            error = webapp.JournalRestoreTemporaryCleanupError(
                ".action-invocations-restore-test.tmp", "OSError", "PermissionError")
            headers = {"Content-Type": "application/json"}
            with patch.object(webapp, "WEB_AUTH_MODE", "lan"), \
                 patch.object(webapp, "DATA_DIR", root), \
                 patch.object(webapp, "ACTION_INVOCATION_JOURNAL", journal), \
                 patch.object(webapp, "RUNTIME", None), \
                 patch.object(webapp, "restore_journal_evidence", side_effect=error), \
                 patch.object(webapp, "append_audit_event"):
                payload = {
                    "confirmation": "RESTORE_VALIDATED_INVOCATION_JOURNAL",
                    "filename": candidate["filename"],
                    "preview_id": preview["preview_id"],
                }
                captured, body = WaitressWSGIAdapterTests._request(
                    "/api/v1/actions/invocations/restore", method="POST",
                    headers=headers, body=json.dumps(payload).encode())
            self.assertTrue(captured["status"].startswith("503 "), body.decode())
            response = json.loads(body)
            self.assertFalse(response["installation_attempted"])
            self.assertEqual(response["temporary_file"], error.filename)
            self.assertFalse(response["replayed"])
            self.assertEqual(active.read_text(), "invalid journal")

    def test_restore_api_rejects_stale_preview_and_wrong_confirmation(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            active = root / "native_action_invocations.json"
            active.write_text("invalid journal")
            candidate = root / "candidate.json"
            candidate.write_text(json.dumps({"schema_version": 1, "revision": 0, "records": []}))
            evidence = webapp.preserve_corrupt_journal_evidence(candidate)
            journal = webapp.UnavailableActionInvocationJournal("unsafe_or_invalid_document", evidence)
            headers = {"Content-Type": "application/json"}
            with patch.object(webapp, "WEB_AUTH_MODE", "lan"), patch.object(webapp, "DATA_DIR", root), patch.object(webapp, "ACTION_INVOCATION_JOURNAL", journal), patch.object(webapp, "RUNTIME", None):
                candidate = webapp.create_journal_restore_candidate(root, evidence["filename"])
                path = "/api/v1/actions/invocations/restore-preview?filename=" + candidate["filename"]
                captured, body = WaitressWSGIAdapterTests._request(path, headers=headers)
                self.assertTrue(captured["status"].startswith("200 "), body.decode())
                preview = json.loads(body)["preview"]
                active.write_text("changed after preview")
                payload = {
                    "confirmation": "wrong",
                    "filename": candidate["filename"],
                    "preview_id": preview["preview_id"],
                }
                captured, body = WaitressWSGIAdapterTests._request(
                    "/api/v1/actions/invocations/restore", method="POST",
                    headers=headers, body=json.dumps(payload).encode())
                self.assertTrue(captured["status"].startswith("400 "))
                payload["confirmation"] = "RESTORE_VALIDATED_INVOCATION_JOURNAL"
                captured, body = WaitressWSGIAdapterTests._request(
                    "/api/v1/actions/invocations/restore", method="POST",
                    headers=headers, body=json.dumps(payload).encode())
                self.assertTrue(captured["status"].startswith("409 "))
                self.assertEqual(active.read_text(), "changed after preview")


class InvocationJournalCandidateApiTests(unittest.TestCase):
    def test_candidate_creation_is_authenticated_and_preserves_original_evidence(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "corrupt.json"
            original = b'{"schema_version":999,"revision":0,"records":[]}'
            source.write_bytes(original)
            evidence = webapp.preserve_corrupt_journal_evidence(source)
            journal = webapp.UnavailableActionInvocationJournal("unsafe_or_invalid_document", evidence)
            headers = {"Content-Type": "application/json"}
            with patch.object(webapp, "WEB_AUTH_MODE", "lan"), patch.object(webapp, "DATA_DIR", root), patch.object(webapp, "ACTION_INVOCATION_JOURNAL", journal), patch.object(webapp, "append_audit_event"):
                direct_preview, direct_body = WaitressWSGIAdapterTests._request(
                    "/api/v1/actions/invocations/restore-preview?filename=" + evidence["filename"],
                    headers=headers)
                self.assertTrue(direct_preview["status"].startswith("409 "), direct_body.decode())
                payload = {"confirmation": "CREATE_JOURNAL_REPAIR_CANDIDATE", "filename": evidence["filename"]}
                captured, body = WaitressWSGIAdapterTests._request(
                    "/api/v1/actions/invocations/restore-candidate", method="POST",
                    headers=headers, body=json.dumps(payload).encode())
                self.assertTrue(captured["status"].startswith("201 "), body.decode())
                candidate = json.loads(body)
                self.assertTrue(candidate["filename"].endswith(".candidate"))
                self.assertEqual((root / "journal-recovery" / evidence["filename"]).read_bytes(), original)
                self.assertEqual((root / "journal-recovery" / candidate["filename"]).read_bytes(), original)


    def test_candidate_api_reports_incomplete_hidden_temp_cleanup_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "corrupt.json"
            source.write_text('{"schema_version":999,"revision":0,"records":[]}')
            evidence = webapp.preserve_corrupt_journal_evidence(source)
            journal = webapp.UnavailableActionInvocationJournal("unsafe_or_invalid_document", evidence)
            error = webapp.JournalCandidateCleanupError(
                ".native-action-invocation-candidate-test.tmp", "OSError", "PermissionError")
            headers = {"Content-Type": "application/json"}
            with patch.object(webapp, "WEB_AUTH_MODE", "lan"), \
                 patch.object(webapp, "DATA_DIR", root), \
                 patch.object(webapp, "ACTION_INVOCATION_JOURNAL", journal), \
                 patch.object(webapp, "create_journal_restore_candidate", side_effect=error), \
                 patch.object(webapp, "append_audit_event"):
                payload = {"confirmation": "CREATE_JOURNAL_REPAIR_CANDIDATE",
                           "filename": evidence["filename"]}
                captured, body = WaitressWSGIAdapterTests._request(
                    "/api/v1/actions/invocations/restore-candidate", method="POST",
                    headers=headers, body=json.dumps(payload).encode())
            self.assertTrue(captured["status"].startswith("503 "), body.decode())
            response = json.loads(body)
            self.assertFalse(response["published"])
            self.assertEqual(response["temporary_file"], error.filename)
            self.assertIn("not a valid repair candidate", response["error"])

    def test_candidate_api_reports_visible_candidate_with_uncertain_durability(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "corrupt.json"
            source.write_text('{"schema_version":999,"revision":0,"records":[]}')
            evidence = webapp.preserve_corrupt_journal_evidence(source)
            journal = webapp.UnavailableActionInvocationJournal("unsafe_or_invalid_document", evidence)
            error = webapp.JournalCandidateDurabilityUncertain("native_action_invocations-test.candidate", "abc123")
            headers = {"Content-Type": "application/json"}
            with patch.object(webapp, "WEB_AUTH_MODE", "lan"), \
                 patch.object(webapp, "DATA_DIR", root), \
                 patch.object(webapp, "ACTION_INVOCATION_JOURNAL", journal), \
                 patch.object(webapp, "create_journal_restore_candidate", side_effect=error), \
                 patch.object(webapp, "append_audit_event"):
                payload = {"confirmation": "CREATE_JOURNAL_REPAIR_CANDIDATE",
                           "filename": evidence["filename"]}
                captured, body = WaitressWSGIAdapterTests._request(
                    "/api/v1/actions/invocations/restore-candidate", method="POST",
                    headers=headers, body=json.dumps(payload).encode())
            self.assertTrue(captured["status"].startswith("503 "), body.decode())
            response = json.loads(body)
            self.assertTrue(response["published"])
            self.assertFalse(response["durability_confirmed"])
            self.assertEqual(response["filename"], error.filename)

class InvocationJournalRestoreDrainTests(unittest.TestCase):
    def test_incomplete_runtime_shutdown_prevents_journal_installation(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            active = root / "native_action_invocations.json"
            active.write_text("corrupt active journal")
            source = root / "candidate-source.json"
            source.write_text(json.dumps({"schema_version": 1, "revision": 0, "records": []}))
            evidence = webapp.preserve_corrupt_journal_evidence(source)
            journal = webapp.UnavailableActionInvocationJournal("unsafe_or_invalid_document", evidence)
            candidate = webapp.create_journal_restore_candidate(root, evidence["filename"])
            preview = webapp.journal_restore_preview(root, active, candidate["filename"])
            runtime = Mock()
            runtime.snapshot.return_value = {"running": False}
            runtime.native_action_service.scheduler._invocation_journal = journal
            runtime.native_action_service.scheduler.is_stopped = False
            runtime.native_action_service.scheduler.lifecycle_snapshot.return_value = {
                "pending_jobs": 0, "running_jobs": 1, "workers_alive": 1,
            }
            headers = {"Content-Type": "application/json"}
            payload = {
                "confirmation": "RESTORE_VALIDATED_INVOCATION_JOURNAL",
                "filename": candidate["filename"],
                "preview_id": preview["preview_id"],
            }
            before = active.read_bytes()
            with patch.object(webapp, "WEB_AUTH_MODE", "lan"), patch.object(webapp, "DATA_DIR", root), patch.object(webapp, "ACTION_INVOCATION_JOURNAL", journal), patch.object(webapp, "RUNTIME", runtime):
                captured, body = WaitressWSGIAdapterTests._request(
                    "/api/v1/actions/invocations/restore", method="POST",
                    headers=headers, body=json.dumps(payload).encode())
            self.assertTrue(captured["status"].startswith("409 "), body.decode())
            self.assertEqual(active.read_bytes(), before)
            runtime.stop.assert_called_once()


class InvocationJournalRestoreBackupDashboardTests(unittest.TestCase):
    def test_dashboard_displays_verified_active_backup_metadata_after_restore(self):
        script = (Path(webapp.__file__).parent / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn("const backup=result.active_backup", script)
        self.assertIn("backup.filename", script)
        self.assertIn("backup.size_bytes", script)
        self.assertIn("backup.sha256", script)


class RecoveryCheckpointStartupOrderingTests(unittest.TestCase):
    def test_latest_checkpoint_is_queued_before_worker_starts(self):
        calls = []
        publisher = Mock()
        publisher.snapshot.return_value = {"configured": True}
        outbox = Mock()
        outbox.verify_against_audit.side_effect = lambda verifier, trusted_checkpoint=None: (
            calls.append("verify") or {"status": "verified"}
        )
        outbox.enqueue.side_effect = lambda checkpoint: calls.append("enqueue")
        audit = Mock()
        audit.export_checkpoint.side_effect = lambda: calls.append("export") or _checkpoint_fixture(3)
        thread = Mock()
        with patch.object(webapp, "RECOVERY_CHECKPOINT_PUBLISHER", publisher), \
             patch.object(webapp, "RECOVERY_CHECKPOINT_OUTBOX", outbox), \
             patch.object(webapp, "RECOVERY_AUDIT_STORE", audit), \
             patch("webapp.threading.Thread", return_value=thread) as thread_factory:
            webapp._start_recovery_checkpoint_outbox_worker()
        self.assertEqual(calls, ["verify", "export", "enqueue"])
        thread_factory.assert_called_once()
        thread.start.assert_called_once()

    def test_checkpoint_chain_mismatch_prevents_worker_start(self):
        publisher = Mock()
        publisher.snapshot.return_value = {"configured": True}
        outbox = Mock()
        outbox.verify_against_audit.return_value = {"status": "mismatch"}
        with patch.object(webapp, "RECOVERY_CHECKPOINT_PUBLISHER", publisher), \
             patch.object(webapp, "RECOVERY_CHECKPOINT_OUTBOX", outbox), \
             patch("webapp.threading.Thread") as thread_factory:
            webapp._start_recovery_checkpoint_outbox_worker()
        thread_factory.assert_not_called()
        outbox.enqueue.assert_not_called()


class RecoveryCheckpointIntegrityDashboardTests(unittest.TestCase):
    def test_dashboard_explains_local_audit_chain_checkpoint_mismatch(self):
        script = (Path(webapp.__file__).parent / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn("checkpoint_integrity_degraded===true", script)
        self.assertIn("does not match the active local recovery-audit chain", script)
        self.assertIn("Preserve both stores and investigate", script)
        self.assertIn("outboxIntegrityRestoreAllowed", script)
        self.assertIn("outboxMutationBlocked", script)

class RecoveryAuditAnchorApiTests(unittest.TestCase):
    def test_operator_can_pin_verified_external_checkpoint(self):
        from action_recovery_audit import RecoveryAuditStore, RecoveryAuditAnchorStore
        with tempfile.TemporaryDirectory() as directory:
            audit_store = RecoveryAuditStore(Path(directory) / "audit.jsonl")
            audit_store.append("native_action_invocation_recovery_test", {})
            checkpoint = audit_store.export_checkpoint()
            anchor = RecoveryAuditAnchorStore(Path(directory) / "anchor.json")
            payload = json.dumps({
                "confirmation": "PIN_EXTERNAL_RECOVERY_CHECKPOINT",
                "checkpoint": checkpoint,
            }).encode()
            with patch.object(webapp, "RECOVERY_AUDIT_STORE", audit_store), \
                 patch.object(webapp, "RECOVERY_AUDIT_ANCHOR", anchor), \
                 patch.object(webapp, "append_audit_event") as append_event, \
                 patch.object(webapp, "WEB_AUTH_MODE", "lan"):
                captured, body = WaitressWSGIAdapterTests._request(
                    "/api/v1/actions/invocations/recovery-audit/checkpoint/anchor",
                    method="POST", headers={"Content-Type": "application/json"}, body=payload)
            self.assertTrue(captured["status"].startswith("200 "), body.decode())
            self.assertEqual(json.loads(body)["anchor"]["sequence"], 1)
            append_event.assert_called_once()

    def test_operator_cannot_pin_checkpoint_from_different_chain(self):
        from action_recovery_audit import RecoveryAuditStore, RecoveryAuditAnchorStore
        with tempfile.TemporaryDirectory() as directory:
            source = RecoveryAuditStore(Path(directory) / "source.jsonl")
            source.append("native_action_invocation_recovery_test", {})
            checkpoint = source.export_checkpoint()
            local = RecoveryAuditStore(Path(directory) / "local.jsonl")
            local.append("native_action_invocation_other_chain", {})
            anchor = RecoveryAuditAnchorStore(Path(directory) / "anchor.json")
            payload = json.dumps({
                "confirmation": "PIN_EXTERNAL_RECOVERY_CHECKPOINT",
                "checkpoint": checkpoint,
            }).encode()
            with patch.object(webapp, "RECOVERY_AUDIT_STORE", local), \
                 patch.object(webapp, "RECOVERY_AUDIT_ANCHOR", anchor), \
                 patch.object(webapp, "WEB_AUTH_MODE", "lan"):
                captured, body = WaitressWSGIAdapterTests._request(
                    "/api/v1/actions/invocations/recovery-audit/checkpoint/anchor",
                    method="POST", headers={"Content-Type": "application/json"}, body=payload)
            self.assertTrue(captured["status"].startswith("409 "), body.decode())
            self.assertEqual(anchor.snapshot()["status"], "not_pinned")

    def test_delivery_status_includes_independent_anchor_state(self):
        from action_recovery_audit import RecoveryAuditAnchorStore
        with tempfile.TemporaryDirectory() as directory:
            anchor = RecoveryAuditAnchorStore(Path(directory) / "anchor.json")
            with patch.object(webapp, "RECOVERY_AUDIT_ANCHOR", anchor), \
                 patch.object(webapp, "WEB_AUTH_MODE", "lan"):
                captured, body = WaitressWSGIAdapterTests._request(
                    "/api/v1/actions/invocations/recovery-audit/checkpoint/delivery")
            self.assertTrue(captured["status"].startswith("200 "), body.decode())
            self.assertEqual(json.loads(body)["anchor"]["status"], "not_pinned")

class RecoveryAuditArchiveRestoreApiTests(unittest.TestCase):
    def test_operator_can_preview_and_restore_audit_archive(self):
        from action_recovery_audit import RecoveryAuditStore, RecoveryAuditAnchorStore, RecoveryAuditArchiveRecovery
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = RecoveryAuditStore(root / "source.jsonl")
            source.append("native_action_invocation_archive_test", {"outcome": "source"})
            checkpoint = source.export_checkpoint()
            archive = source.export_archive()
            anchor = RecoveryAuditAnchorStore(root / "anchor.json")
            anchor.pin(checkpoint, source)
            active = root / "invocation-recovery-audit.jsonl"
            active.write_bytes(b'{"broken":')
            active.chmod(0o600)
            recovery = RecoveryAuditArchiveRecovery(active, anchor)
            with patch.object(webapp, "RECOVERY_AUDIT_ARCHIVE_RECOVERY", recovery), \
                 patch.object(webapp, "RECOVERY_AUDIT_STORE", RecoveryAuditStore(active)), \
                 patch.object(webapp, "WEB_AUTH_MODE", "lan"):
                preview_body = json.dumps({"archive": archive, "checkpoint": checkpoint}).encode()
                captured, body = WaitressWSGIAdapterTests._request(
                    "/api/v1/actions/invocations/recovery-audit/archive/restore/preview",
                    method="POST", headers={"Content-Type": "application/json"}, body=preview_body)
                self.assertTrue(captured["status"].startswith("200 "), body.decode())
                preview = json.loads(body)["preview"]
                restore_body = json.dumps({
                    "confirmation": "RESTORE_RECOVERY_AUDIT_CHAIN",
                    "archive": archive, "checkpoint": checkpoint, "preview_id": preview["preview_id"],
                }).encode()
                captured, body = WaitressWSGIAdapterTests._request(
                    "/api/v1/actions/invocations/recovery-audit/archive/restore",
                    method="POST", headers={"Content-Type": "application/json"}, body=restore_body)
            self.assertTrue(captured["status"].startswith("200 "), body.decode())
            result = json.loads(body)
            self.assertTrue(result["restored"])
            self.assertTrue(result["restart_required"])
            self.assertFalse(result["replayed"])
            self.assertEqual(result["evidence"]["status"], "preserved")
            self.assertEqual(RecoveryAuditStore(active).snapshot()["head"], checkpoint["head"])

    def test_audit_archive_restore_api_rejects_untrusted_checkpoint(self):
        from action_recovery_audit import RecoveryAuditStore, RecoveryAuditAnchorStore, RecoveryAuditArchiveRecovery
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = RecoveryAuditStore(root / "source.jsonl")
            source.append("native_action_invocation_archive_test", {})
            checkpoint = source.export_checkpoint()
            archive = source.export_archive()
            anchor = RecoveryAuditAnchorStore(root / "anchor.json")
            anchor.pin(checkpoint, source)
            active = root / "invocation-recovery-audit.jsonl"
            active.write_bytes(b"corrupt")
            active.chmod(0o600)
            recovery = RecoveryAuditArchiveRecovery(active, anchor)
            other = RecoveryAuditStore(root / "other.jsonl")
            other.append("native_action_invocation_other_chain", {})
            bad_checkpoint = other.export_checkpoint()
            payload = json.dumps({"archive": archive, "checkpoint": bad_checkpoint}).encode()
            with patch.object(webapp, "RECOVERY_AUDIT_ARCHIVE_RECOVERY", recovery), \
                 patch.object(webapp, "RECOVERY_AUDIT_STORE", RecoveryAuditStore(active)), \
                 patch.object(webapp, "WEB_AUTH_MODE", "lan"):
                captured, body = WaitressWSGIAdapterTests._request(
                    "/api/v1/actions/invocations/recovery-audit/archive/restore/preview",
                    method="POST", headers={"Content-Type": "application/json"}, body=payload)
            self.assertTrue(captured["status"].startswith("409 "), body.decode())
            self.assertEqual(active.read_bytes(), b"corrupt")


class RecoveryAuditAnchorRestoreApiTests(unittest.TestCase):
    def test_operator_can_preview_and_restore_anchor_from_current_external_checkpoint(self):
        from action_recovery_audit import RecoveryAuditStore, RecoveryAuditAnchorStore
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            audit_store = RecoveryAuditStore(root / "audit.jsonl")
            audit_store.append("native_action_invocation_recovery_test", {})
            checkpoint = audit_store.export_checkpoint()
            anchor_path = root / "anchor.json"
            anchor_path.write_bytes(b'{"corrupt":')
            anchor_path.chmod(0o600)
            anchor = RecoveryAuditAnchorStore(anchor_path)
            preview_payload = json.dumps({"checkpoint": checkpoint}).encode()
            with patch.object(webapp, "RECOVERY_AUDIT_STORE", audit_store), \
                 patch.object(webapp, "RECOVERY_AUDIT_ANCHOR", anchor), \
                 patch.object(webapp, "WEB_AUTH_MODE", "lan"):
                captured, body = WaitressWSGIAdapterTests._request(
                    "/api/v1/actions/invocations/recovery-audit/checkpoint/anchor/restore/preview",
                    method="POST", headers={"Content-Type": "application/json"}, body=preview_payload)
                self.assertTrue(captured["status"].startswith("200 "), body.decode())
                preview = json.loads(body)["preview"]
                restore_payload = json.dumps({
                    "confirmation": "RESTORE_TRUSTED_RECOVERY_ANCHOR",
                    "checkpoint": checkpoint, "preview_id": preview["preview_id"],
                }).encode()
                with patch.object(webapp, "append_audit_event") as append_event:
                    captured, body = WaitressWSGIAdapterTests._request(
                        "/api/v1/actions/invocations/recovery-audit/checkpoint/anchor/restore",
                        method="POST", headers={"Content-Type": "application/json"}, body=restore_payload)
            self.assertTrue(captured["status"].startswith("200 "), body.decode())
            result = json.loads(body)
            self.assertTrue(result["restored"])
            self.assertTrue(result["restart_required"])
            self.assertFalse(result["replayed"])
            self.assertEqual(result["evidence"]["status"], "preserved")
            self.assertEqual((root / "recovery-audit-anchor-recovery" / result["evidence"]["filename"]).read_bytes(), b'{"corrupt":')
            self.assertEqual(anchor.verify(audit_store)["status"], "verified")
            append_event.assert_called_once()

    def test_anchor_restore_api_rejects_stale_preview(self):
        from action_recovery_audit import RecoveryAuditStore, RecoveryAuditAnchorStore
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            audit_store = RecoveryAuditStore(root / "audit.jsonl")
            audit_store.append("native_action_invocation_recovery_test", {})
            checkpoint = audit_store.export_checkpoint()
            anchor_path = root / "anchor.json"
            anchor_path.write_bytes(b"corrupt")
            anchor_path.chmod(0o600)
            anchor = RecoveryAuditAnchorStore(anchor_path)
            preview = anchor.preview_restore(checkpoint, audit_store)
            anchor_path.write_bytes(b"changed")
            anchor_path.chmod(0o600)
            payload = json.dumps({
                "confirmation": "RESTORE_TRUSTED_RECOVERY_ANCHOR",
                "checkpoint": checkpoint, "preview_id": preview["preview_id"],
            }).encode()
            with patch.object(webapp, "RECOVERY_AUDIT_STORE", audit_store), \
                 patch.object(webapp, "RECOVERY_AUDIT_ANCHOR", anchor), \
                 patch.object(webapp, "WEB_AUTH_MODE", "lan"):
                captured, body = WaitressWSGIAdapterTests._request(
                    "/api/v1/actions/invocations/recovery-audit/checkpoint/anchor/restore",
                    method="POST", headers={"Content-Type": "application/json"}, body=payload)
            self.assertTrue(captured["status"].startswith("409 "), body.decode())
            self.assertEqual(anchor.snapshot()["status"], "unavailable")

class RecoveryAuditAnchorDeliveryTests(unittest.TestCase):
    def test_external_acknowledgement_pins_anchor_before_outbox_completion(self):
        checkpoint = _checkpoint_fixture(2)
        publisher = Mock()
        publisher.snapshot.return_value = {"configured": True}
        publisher.publish.return_value = {"delivery_state": "delivered"}
        outbox = Mock()
        outbox.claim_due.return_value = checkpoint
        anchor = Mock()
        audit_store = Mock()
        manager = Mock()
        manager.attach_mock(anchor, "anchor")
        manager.attach_mock(outbox, "outbox")
        with patch.object(webapp, "RECOVERY_CHECKPOINT_PUBLISHER", publisher), \
             patch.object(webapp, "RECOVERY_CHECKPOINT_OUTBOX", outbox), \
             patch.object(webapp, "RECOVERY_AUDIT_ANCHOR", anchor), \
             patch.object(webapp, "RECOVERY_AUDIT_STORE", audit_store):
            self.assertTrue(webapp._process_recovery_checkpoint_outbox_once())
        pin_call = unittest.mock.call.anchor.pin(checkpoint, audit_store)
        finish_call = unittest.mock.call.outbox.finish_attempt(True, None)
        self.assertLess(manager.mock_calls.index(pin_call), manager.mock_calls.index(finish_call))

    def test_anchor_is_checked_even_when_webhook_is_not_configured(self):
        publisher = Mock()
        publisher.snapshot.return_value = {"configured": False}
        anchor = Mock()
        anchor.verify.return_value = {"status": "mismatch"}
        outbox = Mock()
        with patch.object(webapp, "RECOVERY_CHECKPOINT_PUBLISHER", publisher), \
             patch.object(webapp, "RECOVERY_AUDIT_ANCHOR", anchor), \
             patch.object(webapp, "RECOVERY_CHECKPOINT_OUTBOX", outbox), \
             patch("webapp.threading.Thread") as thread_factory:
            webapp._start_recovery_checkpoint_outbox_worker()
        anchor.verify.assert_called_once()
        outbox.mark_checkpoint_integrity_degraded.assert_called_once()
        thread_factory.assert_not_called()

    def test_anchor_mismatch_blocks_worker_and_marks_outbox_degraded(self):
        publisher = Mock()
        publisher.snapshot.return_value = {"configured": True}
        anchor = Mock()
        anchor.verify.return_value = {"status": "mismatch"}
        outbox = Mock()
        with patch.object(webapp, "RECOVERY_CHECKPOINT_PUBLISHER", publisher), \
             patch.object(webapp, "RECOVERY_AUDIT_ANCHOR", anchor), \
             patch.object(webapp, "RECOVERY_CHECKPOINT_OUTBOX", outbox), \
             patch("webapp.threading.Thread") as thread_factory:
            webapp._start_recovery_checkpoint_outbox_worker()
        outbox.mark_checkpoint_integrity_degraded.assert_called_once()
        outbox.verify_against_audit.assert_not_called()
        thread_factory.assert_not_called()

class SettingsBulkCompareAndSetConflictTests(unittest.TestCase):
    def test_bulk_settings_conflict_returns_exact_stale_keys_without_overwriting(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            settings_path = root / "settings.json"
            settings_path.write_text(json.dumps({
                "twitch_broadcaster_user_id": "987654321",
            }), encoding="utf-8")
            payload = {
                "changes": {"twitch_broadcaster_user_id": "123456789"},
                "reset_keys": [],
                "expected_values": {
                    "twitch_broadcaster_user_id": {"is_set": True, "value": "111111111"},
                },
            }
            with patch.object(webapp, "WEB_AUTH_MODE", "lan"), \
                 patch.object(webapp, "DATA_DIR", root), \
                 patch.object(webapp, "SETTINGS_FILE", settings_path):
                captured, body = WaitressWSGIAdapterTests._request(
                    "/api/v1/settings/bulk", method="POST",
                    headers={"Content-Type": "application/json"},
                    body=json.dumps(payload).encode(),
                )
            self.assertTrue(captured["status"].startswith("409 "), body.decode())
            result = json.loads(body)
            self.assertEqual(result["conflict_keys"], ["twitch_broadcaster_user_id"])
            self.assertEqual(json.loads(settings_path.read_text(encoding="utf-8")), {
                "twitch_broadcaster_user_id": "987654321",
            })


class SettingsBulkAuditMetadataTests(unittest.TestCase):
    def test_settings_bulk_audit_accepts_bounded_allowlisted_setting_key_arrays(self):
        with tempfile.TemporaryDirectory() as directory:
            audit = Path(directory) / "audit.jsonl"
            with patch.object(webapp, "AUDIT_FILE", audit), patch.object(webapp, "DATA_DIR", Path(directory)):
                webapp.append_audit_event("settings_bulk_updated", {
                    "changed_keys": ["twitch_broadcaster_user_id", "twitch_command_prefix"],
                    "reset_keys": [],
                })
                webapp.append_audit_event("settings_reset", {"keys": ["twitch_broadcaster_user_id"]})
            records = [json.loads(line) for line in audit.read_text(encoding="utf-8").splitlines()]
        self.assertEqual(records[0]["metadata"]["changed_keys"],
                         ["twitch_broadcaster_user_id", "twitch_command_prefix"])
        self.assertEqual(records[0]["metadata"]["reset_keys"], [])
        self.assertEqual(records[1]["metadata"]["keys"], ["twitch_broadcaster_user_id"])

    def test_settings_bulk_audit_rejects_unknown_or_unbounded_setting_keys(self):
        with tempfile.TemporaryDirectory() as directory:
            audit = Path(directory) / "audit.jsonl"
            with patch.object(webapp, "AUDIT_FILE", audit), patch.object(webapp, "DATA_DIR", Path(directory)):
                with self.assertRaises(ValueError):
                    webapp.append_audit_event("settings_bulk_updated", {"changed_keys": ["secret_value"]})
                with self.assertRaises(ValueError):
                    webapp.append_audit_event("settings_bulk_updated", {
                        "changed_keys": ["twitch_broadcaster_user_id"] * 13,
                    })


if __name__ == "__main__":
    unittest.main()


class CoordinatedRecoveryPreviewApiTests(unittest.TestCase):
    def test_api_previews_audit_anchor_and_outbox_as_one_recovery_plan(self):
        from action_recovery_audit import RecoveryAuditStore, RecoveryAuditAnchorStore, RecoveryAuditArchiveRecovery
        from recovery_checkpoint_outbox import RecoveryCheckpointOutbox
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = RecoveryAuditStore(root / "source-audit.jsonl")
            source.append("native_action_invocation_coordinated_test", {"outcome": "completed"})
            checkpoint = source.export_checkpoint()
            archive = source.export_archive(checkpoint)
            anchor = RecoveryAuditAnchorStore(root / "anchor.json")
            anchor.pin(checkpoint, source)
            active_audit = root / "invocation-recovery-audit.jsonl"
            active_audit.write_bytes(b'{"broken":')
            active_audit.chmod(0o600)
            audit_store = RecoveryAuditStore(active_audit)
            audit_recovery = RecoveryAuditArchiveRecovery(active_audit, anchor)
            outbox = RecoveryCheckpointOutbox(root / "recovery-checkpoint-outbox.json")
            outbox.enqueue(checkpoint)
            backup = outbox.export_backup()
            payload = json.dumps({
                "archive": archive, "checkpoint": checkpoint, "outbox_backup": backup,
            }).encode()
            with patch.object(webapp, "RECOVERY_AUDIT_STORE", audit_store), \
                 patch.object(webapp, "RECOVERY_AUDIT_ANCHOR", anchor), \
                 patch.object(webapp, "RECOVERY_AUDIT_ARCHIVE_RECOVERY", audit_recovery), \
                 patch.object(webapp, "RECOVERY_CHECKPOINT_OUTBOX", outbox), \
                 patch.object(webapp, "WEB_AUTH_MODE", "lan"):
                captured, body = WaitressWSGIAdapterTests._request(
                    "/api/v1/actions/invocations/recovery-audit/coordinated-recovery/preview",
                    method="POST", headers={"Content-Type": "application/json"}, body=payload)
            self.assertTrue(captured["status"].startswith("200 "), body.decode())
            preview = json.loads(body)["preview"]
            self.assertEqual(preview["status"], "ready")
            self.assertEqual(preview["plan"]["audit_chain"], "restore_from_archive")
            self.assertEqual(preview["plan"]["trusted_anchor"], "keep_existing_verified")
            self.assertEqual(preview["plan"]["checkpoint_outbox"], "keep_existing")
            self.assertEqual(preview["plan"]["pending_checkpoint_reconciliation"], "mark_delivered_without_resend")
            self.assertFalse(preview["replayed"])
            self.assertTrue(preview["restart_required"])
            self.assertEqual(active_audit.read_bytes(), b'{"broken":')
            self.assertIsNotNone(outbox.snapshot()["pending"])


class CoordinatedRecoveryApplyApiTests(unittest.TestCase):
    def test_api_applies_only_the_previewed_plan_and_returns_restart_boundary(self):
        from action_recovery_audit import RecoveryAuditStore, RecoveryAuditAnchorStore, RecoveryAuditArchiveRecovery
        from recovery_checkpoint_outbox import RecoveryCheckpointOutbox
        from coordinated_recovery import build_coordinated_recovery_preview
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            audit_path = root / "invocation-recovery-audit.jsonl"
            audit = RecoveryAuditStore(audit_path)
            audit.append("native_action_invocation_apply_test", {"outcome": "completed"})
            checkpoint = audit.export_checkpoint()
            archive = audit.export_archive(checkpoint)
            anchor = RecoveryAuditAnchorStore(root / "anchor.json")
            anchor.pin(checkpoint, audit)
            audit_recovery = RecoveryAuditArchiveRecovery(audit_path, anchor)
            outbox = RecoveryCheckpointOutbox(root / "outbox.json")
            backup = outbox.export_backup()
            preview = build_coordinated_recovery_preview(
                archive, checkpoint, backup, audit_store=audit,
                archive_recovery=audit_recovery, anchor_store=anchor, outbox=outbox,
            )
            marker = root / "coordinated-recovery-transaction.json"
            payload = json.dumps({
                "archive": archive, "checkpoint": checkpoint, "outbox_backup": backup,
                "preview_id": preview["preview_id"], "confirmation": "APPLY_COORDINATED_RECOVERY",
            }).encode()
            with patch.object(webapp, "RECOVERY_AUDIT_STORE", audit), \
                 patch.object(webapp, "RECOVERY_AUDIT_ANCHOR", anchor), \
                 patch.object(webapp, "RECOVERY_AUDIT_ARCHIVE_RECOVERY", audit_recovery), \
                 patch.object(webapp, "RECOVERY_CHECKPOINT_OUTBOX", outbox), \
                 patch.object(webapp, "RECOVERY_COORDINATED_TRANSACTION_PATH", marker), \
                 patch.object(webapp, "RUNTIME", None), \
                 patch.object(webapp, "WEB_AUTH_MODE", "lan"):
                captured, body = WaitressWSGIAdapterTests._request(
                    "/api/v1/actions/invocations/recovery-audit/coordinated-recovery/apply",
                    method="POST", headers={"Content-Type": "application/json"}, body=payload)
            self.assertTrue(captured["status"].startswith("200 "), body.decode())
            result = json.loads(body)
            self.assertEqual(result["status"], "completed")
            self.assertTrue(result["restart_required"])
            self.assertFalse(result["atomic_across_files"])
            self.assertEqual(result["components"], {"audit_chain": "kept", "checkpoint_outbox": "kept"})
            from coordinated_recovery import read_coordinated_recovery_transaction
            self.assertEqual(read_coordinated_recovery_transaction(marker)["status"], "completed")


    def test_api_previews_and_finalizes_interrupted_transaction_only_when_targets_match(self):
        from action_recovery_audit import RecoveryAuditStore, RecoveryAuditAnchorStore, RecoveryAuditArchiveRecovery
        from recovery_checkpoint_outbox import RecoveryCheckpointOutbox
        from coordinated_recovery import _write_transaction_marker, preview_coordinated_recovery_resolution
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            audit_path = root / "invocation-recovery-audit.jsonl"
            audit = RecoveryAuditStore(audit_path)
            audit.append("native_action_invocation_resolution_test", {"outcome": "completed"})
            checkpoint = audit.export_checkpoint()
            archive = audit.export_archive(checkpoint)
            anchor = RecoveryAuditAnchorStore(root / "anchor.json")
            anchor.pin(checkpoint, audit)
            audit_recovery = RecoveryAuditArchiveRecovery(audit_path, anchor)
            outbox = RecoveryCheckpointOutbox(root / "outbox.json")
            backup = outbox.export_backup()
            marker = root / "coordinated-recovery-transaction.json"
            now = datetime.now(timezone.utc).isoformat()
            _write_transaction_marker(marker, {
                "schema_version": 2, "transaction_id": "9" * 32, "preview_id": "8" * 64,
                "boot_id": "7" * 32, "status": "applying", "started_at": now, "updated_at": now,
                "target": {
                    "archive_sha256": archive["archive_sha256"],
                    "checkpoint_id": checkpoint["checkpoint_id"],
                    "audit_action": "keep_existing",
                    "audit_active_sha256": __import__("hashlib").sha256(audit_path.read_bytes()).hexdigest(),
                    "input_outbox_document_sha256": backup["document_sha256"],
                    "installed_outbox_document_sha256": backup["document_sha256"],
                },
                "components": {"audit_chain": "kept", "checkpoint_outbox": "kept"},
                "error_category": "component_restore_failed",
            })
            common = {
                "archive": archive, "checkpoint": checkpoint, "outbox_backup": backup,
            }
            with patch.object(webapp, "RECOVERY_AUDIT_STORE", audit), \
                 patch.object(webapp, "RECOVERY_AUDIT_ANCHOR", anchor), \
                 patch.object(webapp, "RECOVERY_AUDIT_ARCHIVE_RECOVERY", audit_recovery), \
                 patch.object(webapp, "RECOVERY_CHECKPOINT_OUTBOX", outbox), \
                 patch.object(webapp, "RECOVERY_COORDINATED_TRANSACTION_PATH", marker), \
                 patch.object(webapp, "RUNTIME", None), \
                 patch.object(webapp, "WEB_AUTH_MODE", "lan"):
                captured, body = WaitressWSGIAdapterTests._request(
                    "/api/v1/actions/invocations/recovery-audit/coordinated-recovery/resolve/preview",
                    method="POST", headers={"Content-Type": "application/json"}, body=json.dumps(common).encode())
                self.assertTrue(captured["status"].startswith("200 "), body.decode())
                preview = json.loads(body)
                self.assertEqual(preview["status"], "ready")
                finalize_payload = {
                    **common, "resolution_id": preview["resolution_id"],
                    "confirmation": "FINALIZE_COORDINATED_RECOVERY",
                }
                captured, body = WaitressWSGIAdapterTests._request(
                    "/api/v1/actions/invocations/recovery-audit/coordinated-recovery/resolve",
                    method="POST", headers={"Content-Type": "application/json"}, body=json.dumps(finalize_payload).encode())
            self.assertTrue(captured["status"].startswith("200 "), body.decode())
            result = json.loads(body)
            self.assertEqual(result["status"], "completed")
            self.assertFalse(result["replacements_performed"])
            self.assertTrue(result["restart_required"])


class CoordinatedRecoveryContinuationApiTests(WaitressWSGIAdapterTests):
    def test_api_previews_and_continues_only_the_incomplete_outbox_component(self):
        from action_recovery_audit import RecoveryAuditStore, RecoveryAuditAnchorStore, RecoveryAuditArchiveRecovery
        from recovery_checkpoint_outbox import RecoveryCheckpointOutbox
        from coordinated_recovery import _write_transaction_marker
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            audit_path = root / "invocation-recovery-audit.jsonl"
            audit = RecoveryAuditStore(audit_path)
            audit.append("native_action_invocation_continuation_test", {"outcome": "completed"})
            checkpoint = audit.export_checkpoint()
            archive = audit.export_archive(checkpoint)
            anchor = RecoveryAuditAnchorStore(root / "anchor.json")
            anchor.pin(checkpoint, audit)
            audit_recovery = RecoveryAuditArchiveRecovery(audit_path, anchor)
            outbox = RecoveryCheckpointOutbox(root / "outbox.json")
            backup = outbox.export_backup()
            marker = root / "coordinated-recovery-transaction.json"
            now = datetime.now(timezone.utc).isoformat()
            _write_transaction_marker(marker, {
                "schema_version": 2, "transaction_id": "6" * 32, "preview_id": "5" * 64,
                "boot_id": "4" * 32, "status": "applying", "started_at": now, "updated_at": now,
                "target": {
                    "archive_sha256": archive["archive_sha256"],
                    "checkpoint_id": checkpoint["checkpoint_id"],
                    "audit_action": "keep_existing",
                    "audit_active_sha256": __import__("hashlib").sha256(audit_path.read_bytes()).hexdigest(),
                    "input_outbox_document_sha256": backup["document_sha256"],
                    "installed_outbox_document_sha256": backup["document_sha256"],
                },
                "components": {"audit_chain": "kept", "checkpoint_outbox": "not_started"},
                "error_category": "component_restore_failed",
            })
            outbox.enqueue(checkpoint)
            payload = {"archive": archive, "checkpoint": checkpoint, "outbox_backup": backup}
            with patch.object(webapp, "RECOVERY_AUDIT_STORE", audit), \
                 patch.object(webapp, "RECOVERY_AUDIT_ANCHOR", anchor), \
                 patch.object(webapp, "RECOVERY_AUDIT_ARCHIVE_RECOVERY", audit_recovery), \
                 patch.object(webapp, "RECOVERY_CHECKPOINT_OUTBOX", outbox), \
                 patch.object(webapp, "RECOVERY_COORDINATED_TRANSACTION_PATH", marker), \
                 patch.object(webapp, "RUNTIME", None), \
                 patch.object(webapp, "WEB_AUTH_MODE", "lan"):
                captured, body = WaitressWSGIAdapterTests._request(
                    "/api/v1/actions/invocations/recovery-audit/coordinated-recovery/continue/preview",
                    method="POST", headers={"Content-Type": "application/json"}, body=json.dumps(payload).encode())
                self.assertTrue(captured["status"].startswith("200 "), body.decode())
                preview = json.loads(body)
                self.assertEqual(preview["status"], "ready")
                self.assertEqual(preview["repair_component"], "checkpoint_outbox")
                continue_payload = {
                    **payload, "continuation_id": preview["continuation_id"],
                    "confirmation": "CONTINUE_COORDINATED_RECOVERY",
                }
                captured, body = WaitressWSGIAdapterTests._request(
                    "/api/v1/actions/invocations/recovery-audit/coordinated-recovery/continue",
                    method="POST", headers={"Content-Type": "application/json"}, body=json.dumps(continue_payload).encode())
            self.assertTrue(captured["status"].startswith("200 "), body.decode())
            result = json.loads(body)
            self.assertEqual(result["repaired_component"], "checkpoint_outbox")
            self.assertFalse(result["replayed"])
            self.assertEqual(outbox.export_backup()["document_sha256"], backup["document_sha256"])


    def test_api_rejects_parent_directory_substitution_during_outbox_continuation(self):
        from coordinated_recovery import read_coordinated_recovery_transaction
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "data"
            root.mkdir()
            audit, checkpoint, archive, anchor, audit_recovery, outbox, backup, marker, payload = self._interrupted_outbox_fixture(root)
            active_before = outbox.path.read_bytes()
            moved = Path(directory) / "data-original"
            real_fsync = os.fsync
            calls = {"count": 0}
            def substitute_parent_after_staged_file_sync(fd):
                calls["count"] += 1
                result = real_fsync(fd)
                # The evidence file and evidence directory are synced first;
                # the third fsync is the staged replacement file.
                if calls["count"] == 3:
                    os.rename(root, moved)
                    os.symlink(moved, root, target_is_directory=True)
                return result
            with patch.object(webapp, "RECOVERY_AUDIT_STORE", audit), \
                 patch.object(webapp, "RECOVERY_AUDIT_ANCHOR", anchor), \
                 patch.object(webapp, "RECOVERY_AUDIT_ARCHIVE_RECOVERY", audit_recovery), \
                 patch.object(webapp, "RECOVERY_CHECKPOINT_OUTBOX", outbox), \
                 patch.object(webapp, "RECOVERY_COORDINATED_TRANSACTION_PATH", marker), \
                 patch.object(webapp, "RUNTIME", None), \
                 patch.object(webapp, "WEB_AUTH_MODE", "lan"):
                captured, body = WaitressWSGIAdapterTests._request(
                    "/api/v1/actions/invocations/recovery-audit/coordinated-recovery/continue/preview",
                    method="POST", headers={"Content-Type": "application/json"}, body=json.dumps(payload).encode())
                self.assertTrue(captured["status"].startswith("200 "), body.decode())
                preview = json.loads(body)
                request = {**payload, "continuation_id": preview["continuation_id"],
                           "confirmation": "CONTINUE_COORDINATED_RECOVERY"}
                with patch("recovery_checkpoint_outbox.os.fsync",
                           side_effect=substitute_parent_after_staged_file_sync):
                    captured, body = WaitressWSGIAdapterTests._request(
                        "/api/v1/actions/invocations/recovery-audit/coordinated-recovery/continue",
                        method="POST", headers={"Content-Type": "application/json"}, body=json.dumps(request).encode())
            self.assertTrue(captured["status"].startswith("503 "), body.decode())
            result = json.loads(body)
            self.assertTrue(result["restart_required"])
            self.assertFalse(result["replayed"])
            self.assertTrue(root.is_symlink())
            self.assertEqual((moved / "outbox.json").read_bytes(), active_before)
            self.assertEqual(read_coordinated_recovery_transaction(moved / marker.name)["components"]["checkpoint_outbox"], "not_started")
            evidence = list((moved / "recovery-checkpoint-outbox-recovery").glob("*.evidence"))
            self.assertEqual(len(evidence), 1)
            self.assertEqual(evidence[0].read_bytes(), active_before)

    def test_parent_substitution_failure_is_reinspected_safely_after_process_restart(self):
        import recovery_checkpoint_outbox as outbox_module
        from coordinated_recovery import read_coordinated_recovery_transaction, preview_coordinated_recovery_continuation
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "data"
            root.mkdir()
            audit, checkpoint, archive, anchor_store, audit_recovery, outbox, backup, marker, payload = self._interrupted_outbox_fixture(root)
            active_before = outbox.path.read_bytes()
            moved = Path(directory) / "data-original"
            real_fsync = os.fsync
            calls = {"count": 0}
            def substitute_parent_after_staged_file_sync(fd):
                calls["count"] += 1
                result = real_fsync(fd)
                if calls["count"] == 3:
                    os.rename(root, moved)
                    os.symlink(moved, root, target_is_directory=True)
                return result
            with patch.object(webapp, "RECOVERY_AUDIT_STORE", audit), \
                 patch.object(webapp, "RECOVERY_AUDIT_ANCHOR", anchor_store), \
                 patch.object(webapp, "RECOVERY_AUDIT_ARCHIVE_RECOVERY", audit_recovery), \
                 patch.object(webapp, "RECOVERY_CHECKPOINT_OUTBOX", outbox), \
                 patch.object(webapp, "RECOVERY_COORDINATED_TRANSACTION_PATH", marker), \
                 patch.object(webapp, "RUNTIME", None), \
                 patch.object(webapp, "WEB_AUTH_MODE", "lan"):
                captured, body = WaitressWSGIAdapterTests._request(
                    "/api/v1/actions/invocations/recovery-audit/coordinated-recovery/continue/preview",
                    method="POST", headers={"Content-Type": "application/json"}, body=json.dumps(payload).encode())
                self.assertTrue(captured["status"].startswith("200 "), body.decode())
                preview = json.loads(body)
                request = {**payload, "continuation_id": preview["continuation_id"],
                           "confirmation": "CONTINUE_COORDINATED_RECOVERY"}
                with patch("recovery_checkpoint_outbox.os.fsync", side_effect=substitute_parent_after_staged_file_sync):
                    captured, body = WaitressWSGIAdapterTests._request(
                        "/api/v1/actions/invocations/recovery-audit/coordinated-recovery/continue",
                        method="POST", headers={"Content-Type": "application/json"}, body=json.dumps(request).encode())
            self.assertTrue(captured["status"].startswith("503 "), body.decode())
            self.assertEqual(read_coordinated_recovery_transaction(moved / marker.name)["components"]["checkpoint_outbox"], "not_started")
            # Simulate process exit: release the lifetime singleton lock before
            # loading the exact original directory as a fresh process would.
            with outbox_module._OUTBOX_PROCESS_LOCKS_GUARD:
                lock_key = str(outbox.path.with_name("recovery-checkpoint-outbox.lock").absolute())
                os.close(outbox._process_lock_fd)
                outbox_module._OUTBOX_PROCESS_LOCKS.pop(lock_key, None)
                outbox_module._OUTBOX_ACTIVE_INSTANCES.discard(outbox._process_lock_key)
                outbox._process_lock_fd = -1
            restarted_outbox = outbox_module.RecoveryCheckpointOutbox(moved / "outbox.json")
            self.assertEqual(restarted_outbox.path.read_bytes(), active_before)
            self.assertEqual(restarted_outbox.export_backup()["document_sha256"], backup["document_sha256"])
            self.assertEqual(read_coordinated_recovery_transaction(moved / marker.name)["components"]["checkpoint_outbox"], "not_started")
            self.assertEqual(restarted_outbox.snapshot()["status"], "healthy")
            with outbox_module._OUTBOX_PROCESS_LOCKS_GUARD:
                restarted_key = str(restarted_outbox.path.with_name("recovery-checkpoint-outbox.lock").absolute())
                os.close(restarted_outbox._process_lock_fd)
                outbox_module._OUTBOX_PROCESS_LOCKS.pop(restarted_key, None)
                outbox_module._OUTBOX_ACTIVE_INSTANCES.discard(restarted_outbox._process_lock_key)
                restarted_outbox._process_lock_fd = -1

    def test_api_reports_owned_temp_cleanup_failure_without_touching_unrelated_files(self):
        from coordinated_recovery import read_coordinated_recovery_transaction
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "data"
            root.mkdir()
            audit, checkpoint, archive, anchor, audit_recovery, outbox, backup, marker, payload = self._interrupted_outbox_fixture(root)
            active_before = outbox.path.read_bytes()
            unrelated = root / "operator-evidence.keep"
            unrelated.write_bytes(b"keep this unrelated evidence")
            moved = Path(directory) / "data-original"
            real_fsync = os.fsync
            real_unlink = os.unlink
            calls = {"fsync": 0}
            def substitute_parent_after_staged_file_sync(fd):
                calls["fsync"] += 1
                result = real_fsync(fd)
                if calls["fsync"] == 3:
                    os.rename(root, moved)
                    os.symlink(moved, root, target_is_directory=True)
                return result
            def fail_owned_temp_cleanup(path, *args, **kwargs):
                if isinstance(path, str) and path.startswith(".recovery-checkpoint-outbox-restore-"):
                    raise OSError("injected owned temporary cleanup failure")
                return real_unlink(path, *args, **kwargs)
            with patch.object(webapp, "RECOVERY_AUDIT_STORE", audit), \
                 patch.object(webapp, "RECOVERY_AUDIT_ANCHOR", anchor), \
                 patch.object(webapp, "RECOVERY_AUDIT_ARCHIVE_RECOVERY", audit_recovery), \
                 patch.object(webapp, "RECOVERY_CHECKPOINT_OUTBOX", outbox), \
                 patch.object(webapp, "RECOVERY_COORDINATED_TRANSACTION_PATH", marker), \
                 patch.object(webapp, "RUNTIME", None), \
                 patch.object(webapp, "WEB_AUTH_MODE", "lan"):
                captured, body = WaitressWSGIAdapterTests._request(
                    "/api/v1/actions/invocations/recovery-audit/coordinated-recovery/continue/preview",
                    method="POST", headers={"Content-Type": "application/json"}, body=json.dumps(payload).encode())
                self.assertTrue(captured["status"].startswith("200 "), body.decode())
                preview = json.loads(body)
                request = {**payload, "continuation_id": preview["continuation_id"],
                           "confirmation": "CONTINUE_COORDINATED_RECOVERY"}
                with patch("recovery_checkpoint_outbox.os.fsync", side_effect=substitute_parent_after_staged_file_sync), \
                     patch("recovery_checkpoint_outbox.os.unlink", side_effect=fail_owned_temp_cleanup):
                    captured, body = WaitressWSGIAdapterTests._request(
                        "/api/v1/actions/invocations/recovery-audit/coordinated-recovery/continue",
                        method="POST", headers={"Content-Type": "application/json"}, body=json.dumps(request).encode())
            self.assertTrue(captured["status"].startswith("503 "), body.decode())
            result = json.loads(body)
            self.assertTrue(result["restart_required"])
            self.assertFalse(result["replayed"])
            self.assertEqual((moved / "outbox.json").read_bytes(), active_before)
            self.assertEqual((moved / unrelated.name).read_bytes(), b"keep this unrelated evidence")
            self.assertEqual(read_coordinated_recovery_transaction(moved / marker.name)["components"]["checkpoint_outbox"], "not_started")
            evidence = list((moved / "recovery-checkpoint-outbox-recovery").glob("*.evidence"))
            self.assertEqual(len(evidence), 1)
            self.assertEqual(evidence[0].read_bytes(), active_before)
            abandoned = list(moved.glob(".recovery-checkpoint-outbox-restore-*.tmp"))
            self.assertEqual(len(abandoned), 1)

    def test_owned_temp_cleanup_failure_is_reinspected_after_process_restart(self):
        import recovery_checkpoint_outbox as outbox_module
        from coordinated_recovery import read_coordinated_recovery_transaction
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "data"
            root.mkdir()
            audit, checkpoint, archive, anchor_store, audit_recovery, outbox, backup, marker, payload = self._interrupted_outbox_fixture(root)
            active_before = outbox.path.read_bytes()
            unrelated = root / "operator-evidence.keep"
            unrelated.write_bytes(b"keep this unrelated evidence")
            moved = Path(directory) / "data-original"
            real_fsync = os.fsync
            real_unlink = os.unlink
            calls = {"count": 0}
            def substitute_parent_after_staged_file_sync(fd):
                calls["count"] += 1
                result = real_fsync(fd)
                if calls["count"] == 3:
                    os.rename(root, moved)
                    os.symlink(moved, root, target_is_directory=True)
                return result
            def fail_owned_temp_cleanup(path, *args, **kwargs):
                if isinstance(path, str) and path.startswith(".recovery-checkpoint-outbox-restore-"):
                    raise OSError("injected owned temporary cleanup failure")
                return real_unlink(path, *args, **kwargs)
            with patch.object(webapp, "RECOVERY_AUDIT_STORE", audit), \
                 patch.object(webapp, "RECOVERY_AUDIT_ANCHOR", anchor_store), \
                 patch.object(webapp, "RECOVERY_AUDIT_ARCHIVE_RECOVERY", audit_recovery), \
                 patch.object(webapp, "RECOVERY_CHECKPOINT_OUTBOX", outbox), \
                 patch.object(webapp, "RECOVERY_COORDINATED_TRANSACTION_PATH", marker), \
                 patch.object(webapp, "RUNTIME", None), \
                 patch.object(webapp, "WEB_AUTH_MODE", "lan"):
                captured, body = WaitressWSGIAdapterTests._request(
                    "/api/v1/actions/invocations/recovery-audit/coordinated-recovery/continue/preview",
                    method="POST", headers={"Content-Type": "application/json"}, body=json.dumps(payload).encode())
                self.assertTrue(captured["status"].startswith("200 "), body.decode())
                preview = json.loads(body)
                request = {**payload, "continuation_id": preview["continuation_id"],
                           "confirmation": "CONTINUE_COORDINATED_RECOVERY"}
                with patch("recovery_checkpoint_outbox.os.fsync", side_effect=substitute_parent_after_staged_file_sync), \
                     patch("recovery_checkpoint_outbox.os.unlink", side_effect=fail_owned_temp_cleanup):
                    captured, body = WaitressWSGIAdapterTests._request(
                        "/api/v1/actions/invocations/recovery-audit/coordinated-recovery/continue",
                        method="POST", headers={"Content-Type": "application/json"}, body=json.dumps(request).encode())
            self.assertTrue(captured["status"].startswith("503 "), body.decode())
            abandoned = list(moved.glob(".recovery-checkpoint-outbox-restore-*.tmp"))
            self.assertEqual(len(abandoned), 1)
            self.assertEqual((moved / "outbox.json").read_bytes(), active_before)
            self.assertEqual((moved / unrelated.name).read_bytes(), b"keep this unrelated evidence")
            self.assertEqual(read_coordinated_recovery_transaction(moved / marker.name)["components"]["checkpoint_outbox"], "not_started")
            evidence = list((moved / "recovery-checkpoint-outbox-recovery").glob("*.evidence"))
            self.assertEqual(len(evidence), 1)
            self.assertEqual(evidence[0].read_bytes(), active_before)
            with outbox_module._OUTBOX_PROCESS_LOCKS_GUARD:
                lock_key = str(outbox.path.with_name("recovery-checkpoint-outbox.lock").absolute())
                os.close(outbox._process_lock_fd)
                outbox_module._OUTBOX_PROCESS_LOCKS.pop(lock_key, None)
                outbox_module._OUTBOX_ACTIVE_INSTANCES.discard(outbox._process_lock_key)
                outbox._process_lock_fd = -1
            restarted_outbox = outbox_module.RecoveryCheckpointOutbox(moved / "outbox.json")
            self.assertEqual(restarted_outbox.path.read_bytes(), active_before)
            self.assertEqual(restarted_outbox.snapshot()["status"], "healthy")
            self.assertEqual(read_coordinated_recovery_transaction(moved / marker.name)["components"]["checkpoint_outbox"], "not_started")
            self.assertEqual(len(list(moved.glob(".recovery-checkpoint-outbox-restore-*.tmp"))), 1)
            self.assertEqual((moved / unrelated.name).read_bytes(), b"keep this unrelated evidence")
            with outbox_module._OUTBOX_PROCESS_LOCKS_GUARD:
                restarted_key = str(restarted_outbox.path.with_name("recovery-checkpoint-outbox.lock").absolute())
                os.close(restarted_outbox._process_lock_fd)
                outbox_module._OUTBOX_PROCESS_LOCKS.pop(restarted_key, None)
                outbox_module._OUTBOX_ACTIVE_INSTANCES.discard(restarted_outbox._process_lock_key)
                restarted_outbox._process_lock_fd = -1

    def _interrupted_outbox_fixture(self, root):
        from action_recovery_audit import RecoveryAuditStore, RecoveryAuditAnchorStore, RecoveryAuditArchiveRecovery
        from recovery_checkpoint_outbox import RecoveryCheckpointOutbox
        from coordinated_recovery import _write_transaction_marker
        audit_path = root / "invocation-recovery-audit.jsonl"
        audit = RecoveryAuditStore(audit_path)
        audit.append("native_action_invocation_api_fault_test", {"outcome": "completed"})
        checkpoint = audit.export_checkpoint()
        archive = audit.export_archive(checkpoint)
        anchor = RecoveryAuditAnchorStore(root / "anchor.json")
        anchor.pin(checkpoint, audit)
        audit_recovery = RecoveryAuditArchiveRecovery(audit_path, anchor)
        outbox = RecoveryCheckpointOutbox(root / "outbox.json")
        backup = outbox.export_backup()
        marker = root / "coordinated-recovery-transaction.json"
        now = datetime.now(timezone.utc).isoformat()
        _write_transaction_marker(marker, {
            "schema_version": 2, "transaction_id": "6" * 32, "preview_id": "5" * 64,
            "boot_id": "4" * 32, "status": "applying", "started_at": now, "updated_at": now,
            "target": {
                "archive_sha256": archive["archive_sha256"],
                "checkpoint_id": checkpoint["checkpoint_id"],
                "audit_action": "keep_existing",
                "audit_active_sha256": __import__("hashlib").sha256(audit_path.read_bytes()).hexdigest(),
                "input_outbox_document_sha256": backup["document_sha256"],
                "installed_outbox_document_sha256": backup["document_sha256"],
            },
            "components": {"audit_chain": "kept", "checkpoint_outbox": "not_started"},
            "error_category": "component_restore_failed",
        })
        outbox.enqueue(checkpoint)
        payload = {"archive": archive, "checkpoint": checkpoint, "outbox_backup": backup}
        return audit, checkpoint, archive, anchor, audit_recovery, outbox, backup, marker, payload

    def test_api_returns_503_when_component_restore_fails_before_replacement(self):
        from coordinated_recovery import read_coordinated_recovery_transaction
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            audit, checkpoint, archive, anchor, audit_recovery, outbox, backup, marker, payload = self._interrupted_outbox_fixture(root)
            preview_payload = json.dumps(payload).encode()
            with patch.object(webapp, "RECOVERY_AUDIT_STORE", audit), \
                 patch.object(webapp, "RECOVERY_AUDIT_ANCHOR", anchor), \
                 patch.object(webapp, "RECOVERY_AUDIT_ARCHIVE_RECOVERY", audit_recovery), \
                 patch.object(webapp, "RECOVERY_CHECKPOINT_OUTBOX", outbox), \
                 patch.object(webapp, "RECOVERY_COORDINATED_TRANSACTION_PATH", marker), \
                 patch.object(webapp, "RUNTIME", None), \
                 patch.object(webapp, "WEB_AUTH_MODE", "lan"):
                captured, body = WaitressWSGIAdapterTests._request(
                    "/api/v1/actions/invocations/recovery-audit/coordinated-recovery/continue/preview",
                    method="POST", headers={"Content-Type": "application/json"}, body=preview_payload)
                self.assertTrue(captured["status"].startswith("200 "), body.decode())
                preview = json.loads(body)
                request = {**payload, "continuation_id": preview["continuation_id"],
                           "confirmation": "CONTINUE_COORDINATED_RECOVERY"}
                with patch.object(outbox, "restore_backup", side_effect=OSError("injected pre-replacement failure")):
                    captured, body = WaitressWSGIAdapterTests._request(
                        "/api/v1/actions/invocations/recovery-audit/coordinated-recovery/continue",
                        method="POST", headers={"Content-Type": "application/json"}, body=json.dumps(request).encode())
            self.assertTrue(captured["status"].startswith("503 "), body.decode())
            result = json.loads(body)
            self.assertTrue(result["restart_required"])
            self.assertFalse(result["replayed"])
            self.assertEqual(read_coordinated_recovery_transaction(marker)["components"]["checkpoint_outbox"], "not_started")

    def test_api_returns_503_when_marker_publication_fails_after_component_replacement(self):
        from coordinated_recovery import read_coordinated_recovery_transaction, preview_coordinated_recovery_continuation
        import recovery_checkpoint_outbox as outbox_module
        from recovery_checkpoint_outbox import RecoveryCheckpointOutbox
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            audit, checkpoint, archive, anchor, audit_recovery, outbox, backup, marker, payload = self._interrupted_outbox_fixture(root)
            with patch.object(webapp, "RECOVERY_AUDIT_STORE", audit), \
                 patch.object(webapp, "RECOVERY_AUDIT_ANCHOR", anchor), \
                 patch.object(webapp, "RECOVERY_AUDIT_ARCHIVE_RECOVERY", audit_recovery), \
                 patch.object(webapp, "RECOVERY_CHECKPOINT_OUTBOX", outbox), \
                 patch.object(webapp, "RECOVERY_COORDINATED_TRANSACTION_PATH", marker), \
                 patch.object(webapp, "RUNTIME", None), \
                 patch.object(webapp, "WEB_AUTH_MODE", "lan"):
                captured, body = WaitressWSGIAdapterTests._request(
                    "/api/v1/actions/invocations/recovery-audit/coordinated-recovery/continue/preview",
                    method="POST", headers={"Content-Type": "application/json"}, body=json.dumps(payload).encode())
                self.assertTrue(captured["status"].startswith("200 "), body.decode())
                preview = json.loads(body)
                request = {**payload, "continuation_id": preview["continuation_id"],
                           "confirmation": "CONTINUE_COORDINATED_RECOVERY"}
                with patch("coordinated_recovery._write_transaction_marker",
                           side_effect=OSError("injected marker publication failure")):
                    captured, body = WaitressWSGIAdapterTests._request(
                        "/api/v1/actions/invocations/recovery-audit/coordinated-recovery/continue",
                        method="POST", headers={"Content-Type": "application/json"}, body=json.dumps(request).encode())
            self.assertTrue(captured["status"].startswith("503 "), body.decode())
            result = json.loads(body)
            self.assertTrue(result["restart_required"])
            self.assertFalse(result["replayed"])
            self.assertEqual(read_coordinated_recovery_transaction(marker)["components"]["checkpoint_outbox"], "not_started")
            self.assertEqual(outbox.export_backup()["document_sha256"], backup["document_sha256"])
            # Release the singleton writer exactly as process exit would before reopening.
            with outbox_module._OUTBOX_PROCESS_LOCKS_GUARD:
                lock_key = str(outbox.path.with_name("recovery-checkpoint-outbox.lock").absolute())
                os.close(outbox._process_lock_fd)
                outbox_module._OUTBOX_PROCESS_LOCKS.pop(lock_key, None)
                outbox_module._OUTBOX_ACTIVE_INSTANCES.discard(outbox._process_lock_key)
                outbox._process_lock_fd = -1
            restarted_outbox = RecoveryCheckpointOutbox(root / "outbox.json")
            restarted_audit = __import__("action_recovery_audit").RecoveryAuditStore(root / "invocation-recovery-audit.jsonl")
            restarted_recovery = __import__("action_recovery_audit").RecoveryAuditArchiveRecovery(root / "invocation-recovery-audit.jsonl", anchor)
            after_restart = preview_coordinated_recovery_continuation(
                archive, checkpoint, backup, marker_path=marker, audit_store=restarted_audit,
                archive_recovery=restarted_recovery, anchor_store=anchor, outbox=restarted_outbox)
            self.assertEqual(after_restart["status"], "already_complete")
            self.assertIsNone(after_restart["repair_component"])


    def test_api_returns_503_when_evidence_file_fsync_fails_before_outbox_replace(self):
        from coordinated_recovery import read_coordinated_recovery_transaction
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            audit, checkpoint, archive, anchor, audit_recovery, outbox, backup, marker, payload = self._interrupted_outbox_fixture(root)
            active_before = outbox.path.read_bytes()
            with patch.object(webapp, "RECOVERY_AUDIT_STORE", audit), \
                 patch.object(webapp, "RECOVERY_AUDIT_ANCHOR", anchor), \
                 patch.object(webapp, "RECOVERY_AUDIT_ARCHIVE_RECOVERY", audit_recovery), \
                 patch.object(webapp, "RECOVERY_CHECKPOINT_OUTBOX", outbox), \
                 patch.object(webapp, "RECOVERY_COORDINATED_TRANSACTION_PATH", marker), \
                 patch.object(webapp, "RUNTIME", None), \
                 patch.object(webapp, "WEB_AUTH_MODE", "lan"):
                captured, body = WaitressWSGIAdapterTests._request(
                    "/api/v1/actions/invocations/recovery-audit/coordinated-recovery/continue/preview",
                    method="POST", headers={"Content-Type": "application/json"}, body=json.dumps(payload).encode())
                self.assertTrue(captured["status"].startswith("200 "), body.decode())
                preview = json.loads(body)
                request = {**payload, "continuation_id": preview["continuation_id"],
                           "confirmation": "CONTINUE_COORDINATED_RECOVERY"}
                with patch("recovery_checkpoint_outbox.os.fsync", side_effect=OSError("evidence file fsync fault")):
                    captured, body = WaitressWSGIAdapterTests._request(
                        "/api/v1/actions/invocations/recovery-audit/coordinated-recovery/continue",
                        method="POST", headers={"Content-Type": "application/json"}, body=json.dumps(request).encode())
            self.assertTrue(captured["status"].startswith("503 "), body.decode())
            self.assertTrue(json.loads(body)["restart_required"])
            self.assertFalse(json.loads(body)["replayed"])
            self.assertEqual(outbox.path.read_bytes(), active_before)
            self.assertEqual(read_coordinated_recovery_transaction(marker)["components"]["checkpoint_outbox"], "not_started")

    def test_api_returns_503_when_evidence_directory_fsync_fails_before_outbox_replace(self):
        from coordinated_recovery import read_coordinated_recovery_transaction
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            audit, checkpoint, archive, anchor, audit_recovery, outbox, backup, marker, payload = self._interrupted_outbox_fixture(root)
            active_before = outbox.path.read_bytes()
            real_fsync = os.fsync
            calls = {"count": 0}
            def fail_evidence_directory_sync(fd):
                calls["count"] += 1
                if calls["count"] == 2:
                    raise OSError("evidence directory fsync fault")
                return real_fsync(fd)
            with patch.object(webapp, "RECOVERY_AUDIT_STORE", audit), \
                 patch.object(webapp, "RECOVERY_AUDIT_ANCHOR", anchor), \
                 patch.object(webapp, "RECOVERY_AUDIT_ARCHIVE_RECOVERY", audit_recovery), \
                 patch.object(webapp, "RECOVERY_CHECKPOINT_OUTBOX", outbox), \
                 patch.object(webapp, "RECOVERY_COORDINATED_TRANSACTION_PATH", marker), \
                 patch.object(webapp, "RUNTIME", None), \
                 patch.object(webapp, "WEB_AUTH_MODE", "lan"):
                captured, body = WaitressWSGIAdapterTests._request(
                    "/api/v1/actions/invocations/recovery-audit/coordinated-recovery/continue/preview",
                    method="POST", headers={"Content-Type": "application/json"}, body=json.dumps(payload).encode())
                self.assertTrue(captured["status"].startswith("200 "), body.decode())
                preview = json.loads(body)
                request = {**payload, "continuation_id": preview["continuation_id"],
                           "confirmation": "CONTINUE_COORDINATED_RECOVERY"}
                with patch("recovery_checkpoint_outbox.os.fsync", side_effect=fail_evidence_directory_sync):
                    captured, body = WaitressWSGIAdapterTests._request(
                        "/api/v1/actions/invocations/recovery-audit/coordinated-recovery/continue",
                        method="POST", headers={"Content-Type": "application/json"}, body=json.dumps(request).encode())
            self.assertTrue(captured["status"].startswith("503 "), body.decode())
            self.assertTrue(json.loads(body)["restart_required"])
            self.assertFalse(json.loads(body)["replayed"])
            self.assertEqual(outbox.path.read_bytes(), active_before)
            self.assertEqual(read_coordinated_recovery_transaction(marker)["components"]["checkpoint_outbox"], "not_started")
            evidence = list((root / "recovery-checkpoint-outbox-recovery").glob("*.evidence"))
            self.assertEqual(len(evidence), 1)
            self.assertEqual(evidence[0].read_bytes(), active_before)


class ReusableSubactionSetHealthApiTests(unittest.TestCase):
    def test_health_endpoint_exposes_only_bounded_storage_diagnostics(self):
        source = (Path(webapp.__file__).parent / "webapp.py").read_text(encoding="utf-8")
        self.assertIn('self.path == "/api/v1/actions/subaction-sets/health"', source)
        self.assertIn('REUSABLE_SUBACTION_SET_STORE.inspect()', source)
        self.assertIn('"set_count": len(document["sets"])', (Path(webapp.__file__).parent / "reusable_subaction_sets.py").read_text(encoding="utf-8"))


class ReusableSubactionSetRecoveryApiContractTests(unittest.TestCase):
    def test_recovery_routes_require_fingerprint_confirmation_and_audit(self):
        source = (Path(webapp.__file__).parent / "webapp.py").read_text(encoding="utf-8")
        self.assertIn('"/api/v1/actions/subaction-sets/recovery/preview"', source)
        self.assertIn('"/api/v1/actions/subaction-sets/recovery/restore"', source)
        self.assertIn('"expected_fingerprint", "confirmation"', source)
        self.assertIn('"RESTORE_LAST_GOOD_REUSABLE_SETS"', (Path(webapp.__file__).parent / "reusable_subaction_sets.py").read_text(encoding="utf-8"))
        self.assertIn('native_reusable_subaction_sets_restored', source)
        self.assertIn("Reusable sub-action storage diagnostics are temporarily unavailable.", source)
        self.assertIn("Reusable sub-action recovery preview is temporarily unavailable.", source)
        self.assertIn('self.send_json(503, {"error": "Reusable sub-action storage is temporarily unavailable."})', source)
        self.assertIn("Reusable-set recovery could not safely access storage or preserve evidence.", source)
        self.assertIn("A valid preview fingerprint and exact recovery confirmation are required.", source)


class ReusableSubactionSetRecoveryPanelTests(unittest.TestCase):
    def test_dashboard_exposes_explicit_inspect_and_confirmed_restore_controls(self):
        source = (Path(webapp.__file__).parent / "web" / "index.html").read_text(encoding="utf-8")
        script = (Path(webapp.__file__).parent / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn('id="actions-subaction-set-recovery-inspect"', source)
        self.assertIn('id="actions-subaction-set-recovery-restore"', source)
        self.assertIn("RESTORE_LAST_GOOD_REUSABLE_SETS", script)
        self.assertIn("evidence_file", script)

class ReusableSubactionSetWriteContentionApiTests(unittest.TestCase):
    def test_import_save_and_delete_map_storage_os_errors_to_service_unavailable(self):
        source = (Path(webapp.__file__).parent / "webapp.py").read_text(encoding="utf-8")
        cases = (
            ("/api/v1/actions/subaction-sets/import", "/api/v1/actions/subaction-sets/save",
             "Reusable-set storage is busy or unavailable; import was not confirmed."),
            ("/api/v1/actions/subaction-sets/save", "/api/v1/actions/subaction-sets/delete",
             "Reusable-set storage is busy or unavailable; save was not confirmed."),
            ("/api/v1/actions/subaction-sets/delete", "/api/v1/commands-redeems/profile/save",
             "Reusable-set storage is busy or unavailable; delete was not confirmed."),
        )
        for start, end, message in cases:
            with self.subTest(endpoint=start):
                route = source[source.index(f'if self.path == "{start}":'):
                               source.index(f'if self.path == "{end}":')]
                self.assertIn("except OSError:", route)
                self.assertIn("self.send_json(503", route)
                self.assertIn(message, route)

    def test_storage_contention_handling_preserves_revision_conflicts(self):
        source = (Path(webapp.__file__).parent / "webapp.py").read_text(encoding="utf-8")
        for endpoint in ("save", "delete"):
            start = f'if self.path == "/api/v1/actions/subaction-sets/{endpoint}":'
            route = source[source.index(start):source.index('if self.path == "/api/v1/commands-redeems/profile/save":')]
            self.assertIn('if str(exc) == "conflict":', route)
            self.assertIn('self.send_json(409', route)

class ReusableSubactionSetPostCommitAuditTests(unittest.TestCase):
    def test_committed_mutations_return_revision_even_when_audit_recording_fails(self):
        source = (Path(webapp.__file__).parent / "webapp.py").read_text(encoding="utf-8")
        helper = source[source.index("def _append_reusable_set_audit_event"):
                        source.index("def read_recent_audit_events")]
        self.assertIn("append_audit_event(event, metadata)", helper)
        self.assertIn("except Exception:", helper)
        self.assertIn("return False", helper)
        self.assertIn("return True", helper)
        for event in ("native_reusable_subaction_sets_imported", "native_reusable_subaction_set_saved",
                      "native_reusable_subaction_set_deleted"):
            with self.subTest(event=event):
                self.assertIn(event, source)
        self.assertGreaterEqual(source.count('"audit_recorded": audit_recorded'), 3)
        self.assertIn("Reusable sub-action mutation committed but its audit event could not be recorded.", source)

    def test_post_commit_audit_failure_is_not_reported_as_mutation_failure(self):
        source = (Path(webapp.__file__).parent / "webapp.py").read_text(encoding="utf-8")
        for start, end in (
            ("/api/v1/actions/subaction-sets/import", "/api/v1/actions/subaction-sets/save"),
            ("/api/v1/actions/subaction-sets/save", "/api/v1/actions/subaction-sets/delete"),
            ("/api/v1/actions/subaction-sets/delete", "/api/v1/commands-redeems/profile/save"),
        ):
            route = source[source.index(f'if self.path == "{start}":'):
                           source.index(f'if self.path == "{end}":')]
            self.assertIn("audit_recorded = _append_reusable_set_audit_event", route)
            self.assertIn("self.send_json(200", route)

class ReusableSubactionSetAuditWarningDashboardTests(unittest.TestCase):
    def test_import_update_and_delete_surface_committed_audit_failures(self):
        source = (Path(webapp.__file__).parent / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn('result.audit_recorded===false', source)
        self.assertIn('data.audit_recorded===false', source)
        self.assertIn("Audit logging failed after the import committed. Do not retry; refresh the library.", source)
        self.assertIn("Audit logging failed after the update committed. Do not retry; the updated set is already saved.", source)
        self.assertIn("Audit logging failed after deletion committed. Do not retry; the set is already deleted.", source)

    def test_successful_mutation_state_is_applied_before_audit_warning(self):
        source = (Path(webapp.__file__).parent / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        import_pos = source.index('state.setsRevision=result.revision;state.sets=result.sets;input.value="";renderSubactionSets();')
        import_warning = source.index('result.audit_recorded===false', import_pos)
        update_pos = source.index('state.setsRevision=data.revision;state.sets=data.sets;', source.index('const updateSelectedSubactionSet'))
        update_warning = source.index('data.audit_recorded===false', update_pos)
        delete_pos = source.index('state.setsRevision=data.revision;state.sets=data.sets;renderSubactionSets();', source.index('const deleteSelectedSubactionSet'))
        delete_warning = source.index('data.audit_recorded===false', delete_pos)
        self.assertLess(import_pos, import_warning)
        self.assertLess(update_pos, update_warning)
        self.assertLess(delete_pos, delete_warning)

class ReusableSubactionSetAmbiguousResponseTests(unittest.TestCase):
    def test_ambiguous_mutation_responses_refresh_library_before_retry_guidance(self):
        source = (Path(webapp.__file__).parent / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        helper = source[source.index("const handleReusableSetMutationError="):
                        source.index("const regenerateSubactionIds=")]
        self.assertIn("const refreshed=await loadSubactionSets()", helper)
        self.assertIn("inspect it before deciding whether to retry", helper)
        self.assertIn("reload the Actions tab before retrying", helper)
        self.assertIn("if(error.status===409)", helper)
        self.assertIn("if(!error.status||error.status>=500)", helper)
        self.assertIn("return true", source[source.index("const loadSubactionSets="):source.index("const handleReusableSetMutationError=")])
        self.assertIn("return false", source[source.index("const loadSubactionSets="):source.index("const handleReusableSetMutationError=")])

    def test_import_update_and_delete_share_ambiguous_response_reconciliation(self):
        source = (Path(webapp.__file__).parent / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        for operation in ("import", "update", "delete"):
            with self.subTest(operation=operation):
                self.assertIn('handleReusableSetMutationError(error,"'+operation+'")', source)

class ReusableSubactionSetSaveReconciliationTests(unittest.TestCase):
    def test_reconciliation_can_refresh_while_mutation_wrapper_holds_write_guard(self):
        source = (Path(webapp.__file__).parent / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        loader = source[source.index("const loadSubactionSets="):source.index("const handleReusableSetMutationError=")]
        self.assertIn("({duringWrite=false}={})", loader)
        self.assertIn("state.setsWriteInFlight&&!duringWrite", loader)
        handler = source[source.index("const handleReusableSetMutationError="):source.index("const regenerateSubactionIds=")]
        self.assertIn("loadSubactionSets({duringWrite:true})", handler)

    def test_both_save_entry_points_warn_on_audit_failure_and_reconcile_ambiguous_errors(self):
        source = (Path(webapp.__file__).parent / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        for start, end in (("const saveSelectedStepsAsSet=", "const saveSelectedSubactionSet="),
                           ("const saveSelectedSubactionSet=", "const exportSubactionSets=")):
            block = source[source.index(start):source.index(end)]
            self.assertIn("data.audit_recorded===false", block)
            self.assertIn('handleReusableSetMutationError(error,"save")', block)

    def test_revision_conflict_refreshes_library_before_retry_guidance(self):
        source = (Path(webapp.__file__).parent / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        handler = source[source.index("const handleReusableSetMutationError="):source.index("const regenerateSubactionIds=")]
        conflict = handler[handler.index("if(error.status===409)"):handler.index("if(!error.status||error.status>=500)")]
        self.assertIn("loadSubactionSets({duringWrite:true})", conflict)
        self.assertIn("latest library has been loaded", conflict)
        self.assertIn("was rejected without applying your stale revision", conflict)

class ReusableSubactionSetRecoverySerializationTests(unittest.TestCase):
    def test_restore_runs_under_shared_write_guard_and_refreshes_before_release(self):
        source = (Path(webapp.__file__).parent / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        restore = source[source.index("const restoreReusableSetRecovery="):source.index("const importSubactionSets=")]
        self.assertIn('loadSubactionSets({duringWrite:true})', restore)
        self.assertNotIn("await inspectReusableSetRecovery()", restore)
        self.assertIn('withSubactionSetWrite(restoreReusableSetRecovery).then(acquired=>{if(acquired!==false)inspectReusableSetRecovery()})', source)

    def test_busy_write_guard_does_not_trigger_recovery_inspection(self):
        source = (Path(webapp.__file__).parent / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        wrapper = source[source.index("const withSubactionSetWrite="):source.index("const renderSubactionSets=")]
        handler = source[source.index('byId("actions-subaction-set-recovery-restore").addEventListener'):source.index('byId("actions-subaction-set-picker").addEventListener')]
        self.assertIn('return false}', wrapper)
        self.assertIn('if(acquired!==false)inspectReusableSetRecovery()', handler)

    def test_recovery_controls_are_disabled_during_library_mutations(self):
        source = (Path(webapp.__file__).parent / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        render = source[source.index("const renderSubactionSets="):source.index("const loadSubactionSets=")]
        self.assertIn('byId("actions-subaction-set-recovery-inspect").disabled=state.setsWriteInFlight', render)
        self.assertIn('state.setsWriteInFlight||!reusableSetRecoveryPreview?.recoverable', render)

    def test_recovery_inspection_ignores_stale_concurrent_responses(self):
        source = (Path(webapp.__file__).parent / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        inspect = source[source.index("const inspectReusableSetRecovery="):source.index("const restoreReusableSetRecovery=")]
        self.assertIn("const generation=++recoveryInspectionGeneration", inspect)
        self.assertIn('api("/api/v1/actions/subaction-sets/recovery/preview",{feedback:false})', inspect)
        self.assertNotIn('api("/api/v1/actions/subaction-sets/health",{feedback:false})', inspect)
        self.assertIn('JSON.stringify({preview},null,2)', inspect)
        self.assertIn("generation!==recoveryInspectionGeneration||state.setsWriteInFlight", inspect)
        self.assertIn('byId("actions-subaction-set-recovery-restore").disabled=true', inspect)

    def test_library_mutation_invalidates_inflight_recovery_inspection(self):
        source = (Path(webapp.__file__).parent / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        wrapper = source[source.index("const withSubactionSetWrite="):source.index("const renderSubactionSets=")]
        self.assertIn("recoveryInspectionGeneration++", wrapper)

    def test_write_guard_releases_even_when_dashboard_rendering_throws(self):
        source = (Path(webapp.__file__).parent / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        wrapper = source[source.index("const withSubactionSetWrite="):source.index("const renderSubactionSets=")]
        self.assertLess(wrapper.index("try{"), wrapper.index("renderSubactionSets()"))
        self.assertIn("finally{", wrapper)
        self.assertIn("state.setsWriteInFlight=false", wrapper)
        self.assertIn('console.error("Could not render reusable-set write state."', wrapper)
        self.assertIn('console.error("Could not render reusable-set completion state."', wrapper)
    def test_runtime_dashboard_displays_event_queue_and_stale_callback_diagnostics(self):
        source = (Path(webapp.__file__).parent / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn('Queue ${runtime.event_queue_depth??0}/${runtime.event_queue_capacity??"—"}', source)
        self.assertIn('Stale callbacks ${runtime.stale_connection_events||0}', source)
        self.assertIn('transport ${runtime.native_twitch_state||"unknown"}', source)


class UnavailableInvocationJournalInventoryTests(unittest.TestCase):
    def test_inventory_inspector_failure_does_not_block_unavailable_sentinel(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            recovery = root / "journal-recovery"
            recovery.mkdir(mode=0o700)
            artifact = recovery / "native_action_invocations-partial.evidence"
            artifact.write_bytes(b"partial")

            with patch.object(
                webapp, "inspect_unverified_evidence_files",
                side_effect=RuntimeError("diagnostic inspector failed"),
            ):
                journal = webapp._build_unavailable_action_invocation_journal(
                    root, "storage_unavailable"
                )

            snapshot = journal.snapshot()
            self.assertEqual(
                snapshot["recovery"]["unverified_evidence_files"],
                {"status": "unavailable", "count": 0, "items": [], "truncated": False},
            )
            self.assertEqual(
                snapshot["recovery"]["orphaned_candidate_temps"]["status"], "clear"
            )
            self.assertEqual(artifact.read_bytes(), b"partial")

    def test_semantically_inconsistent_inventory_results_are_unavailable(self):
        malformed_results = (
            {"status": "clear", "count": 1, "items": [{"filename": "x"}], "truncated": False},
            {"status": "clear", "count": 0, "items": [], "truncated": True},
            {"status": "unavailable", "count": 1, "items": [{"filename": "x"}], "truncated": False},
            {"status": "detected", "count": 0, "items": [], "truncated": False},
            {"status": "detected", "count": 1, "items": [{"filename": "x"}], "truncated": True},
        )
        with tempfile.TemporaryDirectory() as directory:
            for malformed in malformed_results:
                with self.subTest(result=malformed), patch.object(
                    webapp, "inspect_unverified_evidence_files", return_value=malformed
                ):
                    journal = webapp._build_unavailable_action_invocation_journal(
                        directory, "storage_unavailable"
                    )
                    self.assertEqual(
                        journal.snapshot()["recovery"]["unverified_evidence_files"],
                        {"status": "unavailable", "count": 0, "items": [], "truncated": False},
                    )

    def test_malformed_inventory_result_is_reported_as_unavailable(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            recovery = root / "journal-recovery"
            recovery.mkdir(mode=0o700)

            with patch.object(
                webapp, "inspect_unverified_evidence_files",
                return_value={"status": "detected", "count": "one", "items": [], "truncated": False},
            ):
                journal = webapp._build_unavailable_action_invocation_journal(
                    root, "storage_unavailable"
                )

            self.assertEqual(
                journal.snapshot()["recovery"]["unverified_evidence_files"],
                {"status": "unavailable", "count": 0, "items": [], "truncated": False},
            )

    def test_storage_failure_retains_all_recovery_inventories(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            recovery = root / "journal-recovery"
            recovery.mkdir(mode=0o700)
            artifact = recovery / "native_action_invocations-partial.evidence"
            artifact.write_bytes(b"partial forensic copy")
            journal = webapp._build_unavailable_action_invocation_journal(
                root, "storage_unavailable"
            )
            snapshot = journal.snapshot()
            inventory = snapshot["recovery"]["unverified_evidence_files"]
            self.assertEqual(inventory["status"], "detected")
            self.assertEqual(inventory["count"], 1)
            self.assertEqual(inventory["items"][0]["filename"], artifact.name)
            self.assertEqual(inventory["items"][0]["category"], "unverified")
            self.assertEqual(artifact.read_bytes(), b"partial forensic copy")

    def test_invalid_document_failure_retains_evidence_and_inventory(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            recovery = root / "journal-recovery"
            recovery.mkdir(mode=0o700)
            artifact = recovery / "native_action_invocations-partial.evidence"
            artifact.write_bytes(b"partial")
            evidence = {"status": "preserved", "filename": "native_action_invocations-bad.evidence"}
            journal = webapp._build_unavailable_action_invocation_journal(
                root, "unsafe_or_invalid_document", evidence
            )
            snapshot = journal.snapshot()
            self.assertEqual(snapshot["evidence"], evidence)
            self.assertEqual(
                snapshot["recovery"]["unverified_evidence_files"]["count"], 1
            )


class MembershipGroupsWebApiWiringTests(unittest.TestCase):
    def test_authenticated_membership_group_api_exposes_read_and_mutations(self):
        from pathlib import Path
        source = Path(__file__).resolve().parents[1].joinpath("webapp.py").read_text(encoding="utf-8")
        self.assertIn('self.path == "/api/v1/membership-groups"', source)
        for endpoint in (
            "/api/v1/membership-groups/create",
            "/api/v1/membership-groups/rename",
            "/api/v1/membership-groups/delete",
            "/api/v1/membership-groups/members/add",
            "/api/v1/membership-groups/members/remove",
            "/api/v1/membership-groups/import/preview",
            "/api/v1/membership-groups/import",
        ):
            self.assertIn(endpoint, source)
        self.assertIn("MembershipGroupStore(DATA_DIR / \"membership_groups.json\")", source)
        self.assertIn('payload["confirmation"] != "REPLACE MEMBERSHIP GROUPS"', source)
        self.assertIn("except MembershipConflict", source)


class MembershipGroupAuditFailureTests(unittest.TestCase):
    def test_membership_dashboard_surfaces_activity_audit_failure(self):
        script = (Path(webapp.__file__).parent / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn('result.audit_recorded===false)status("Membership change saved; activity audit unavailable.")', script)
        self.assertIn('result.audit_recorded===false)status("Group created; activity audit unavailable.")', script)
        self.assertIn('if(result.audit_recorded===false)setStatus("Groups restored; activity audit unavailable.")', script)

    def test_membership_rename_returns_audit_outcome(self):
        headers = {"Content-Type": "application/json"}
        store = Mock()
        store.rename_group.return_value = {"id": "regulars", "name": "VIPs", "members": []}
        store.snapshot.return_value = {"revision": 2, "groups": []}
        with patch.object(webapp, "WEB_AUTH_MODE", "lan"), \
             patch.object(webapp, "MEMBERSHIP_GROUP_STORE", store), \
             patch.object(webapp, "append_audit_event", side_effect=OSError("audit unavailable")), \
             patch.object(webapp.LOG, "exception"):
            captured, body = WaitressWSGIAdapterTests._request(
                "/api/v1/membership-groups/rename", method="POST",
                headers=headers, body=json.dumps({
                    "group_id": "regulars", "name": "VIPs", "expected_revision": 1,
                }).encode())
        self.assertTrue(captured["status"].startswith("200 "), body.decode())
        self.assertFalse(json.loads(body)["audit_recorded"])
        store.rename_group.assert_called_once_with("regulars", "VIPs", 1)

    def test_group_creation_remains_successful_when_activity_audit_fails(self):
        headers = {"Content-Type": "application/json"}
        store = Mock()
        store.create_group.return_value = {"id": "regulars", "name": "Regulars", "members": []}
        store.snapshot.return_value = {"revision": 1, "groups": []}
        with patch.object(webapp, "WEB_AUTH_MODE", "lan"), \
             patch.object(webapp, "MEMBERSHIP_GROUP_STORE", store), \
             patch.object(webapp, "append_audit_event", side_effect=OSError("audit unavailable")), \
             patch.object(webapp.LOG, "exception") as log_exception:
            captured, body = WaitressWSGIAdapterTests._request(
                "/api/v1/membership-groups/create", method="POST",
                headers=headers, body=json.dumps({
                    "name": "Regulars", "expected_revision": 0,
                }).encode())
        self.assertTrue(captured["status"].startswith("201 "), body.decode())
        result = json.loads(body)
        self.assertEqual(result["group"]["id"], "regulars")
        self.assertEqual(result["revision"], 1)
        self.assertFalse(result["audit_recorded"])
        store.create_group.assert_called_once_with("Regulars", expected_revision=0)
        log_exception.assert_called_once()

    def test_membership_audit_helper_reports_success_and_failure(self):
        with patch.object(webapp, "append_audit_event") as audit:
            self.assertTrue(webapp._append_activity_audit_best_effort("test"))
            audit.assert_called_once_with("test", None)
        with patch.object(webapp, "append_audit_event", side_effect=OSError("offline")), \
             patch.object(webapp.LOG, "exception") as log_exception:
            self.assertFalse(webapp._append_activity_audit_best_effort("test"))
            log_exception.assert_called_once()


class TwitchEventSubRetryDashboardTests(unittest.TestCase):
    def test_optional_event_rows_render_retry_lifecycle_and_countdown(self):
        root = Path(webapp.__file__).parent
        script = (root / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn('retryInfo.status', script)
        self.assertIn('"manual_pending","running","exhausted"', script)
        self.assertIn('"Next retry in "', script)
        self.assertIn('Recovery is currently running.', script)
        self.assertIn('Automatic retries are exhausted', script)
        self.assertIn('button.disabled=data.state!=="connected"||retryStatus==="running"||retryStatus==="manual_pending"', script)
        self.assertIn('"Recovering…"', script)
        self.assertIn('"Retry queued"', script)

    def test_provider_health_panel_renders_validated_twitch_chat_cooldown(self):
        root = Path(webapp.__file__).parent
        script = (root / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn("adapterDiagnostics.chat_delivery_cooldown", script)
        self.assertIn("adapterDiagnostics.chat_delivery_metrics", script)
        self.assertIn("transport.connection_history", script)
        self.assertIn('connectionHistoryDetail="\\n  Connection reliability: "', script)
        self.assertIn("transport.connection_history_storage", script)
        self.assertIn("transport.connection_duration", script)
        self.assertIn('"\\n  Session uptime: "', script)
        self.assertIn('"\\n  Current outage: "', script)
        self.assertIn("formatConnectionDuration", script)
        self.assertIn("transport.connection_reliability", script)
        self.assertIn('"\\n  Historical reliability: "', script)
        self.assertIn("average_session_uptime_seconds", script)
        self.assertIn("longest_outage_seconds", script)
        self.assertIn('chatMetrics="\\n  Chat sends: "', script)
        self.assertIn('metrics.attempts===metrics.sent+metrics.rejected+metrics.retryable_failure+metrics.permanent_failure+metrics.unknown', script)
        self.assertIn('"Chat sends: "+metrics.sent+" sent · "+metrics.rejected+" rejected · "+metrics.retryable_failure+" retryable · "+metrics.permanent_failure+" failed · "+metrics.unknown+" unknown', script)
        self.assertIn('cooldown.active&&cooldown.remaining_seconds>0?"rate limited · retry in "', script)
        self.assertIn('cooldown.remaining_seconds.toFixed(1)+"s":"ready"', script)
        self.assertIn("Number.isFinite(cooldown.remaining_seconds)", script)
        self.assertIn("cooldown.remaining_seconds<=86400", script)
        self.assertIn('chatCooldown="\\n  Twitch chat delivery: "', script)

    def test_provider_health_panel_renders_validated_required_chat_retry_details(self):
        root = Path(webapp.__file__).parent
        script = (root / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn('transport.required_chat_retry', script)
        self.assertIn('"scheduled","exhausted"', script)
        self.assertIn('"next in "', script)
        self.assertIn('latest.reason', script)
        self.assertIn('latest.at', script)


class InterruptedInvocationReviewApiTests(unittest.TestCase):
    def test_list_and_acknowledge_use_opaque_references_and_never_replay(self):
        headers = {"Content-Type": "application/json"}
        service = Mock()
        service.interrupted_invocation_review_snapshot.return_value = {
            "status": "healthy", "revision": 4,
            "records": [{"reference": "a" * 64, "action_id": "welcome",
                         "queue_id": "default", "created_at": "2026-12-26T10:00:00Z",
                         "updated_at": "2026-12-26T10:01:00Z",
                         "acknowledged": False, "acknowledged_at": None}],
            "truncated": False, "replayed": False,
        }
        service.acknowledge_interrupted_invocations.return_value = {
            "acknowledged_count": 1, "revision": 5,
            "replayed": False, "state_changed": True,
        }
        runtime = Mock()
        runtime.native_action_service = service
        with patch.object(webapp, "WEB_AUTH_MODE", "lan"), \
             patch.object(webapp, "RUNTIME", runtime), \
             patch.object(webapp, "append_audit_event") as audit:
            captured, body = WaitressWSGIAdapterTests._request(
                "/api/v1/actions/invocations/review", method="POST",
                headers=headers, body=json.dumps({"operation": "list"}).encode())
            self.assertTrue(captured["status"].startswith("200 "), body.decode())
            listed = json.loads(body)
            self.assertEqual(listed["records"][0]["reference"], "a" * 64)
            self.assertNotIn("job_id", body.decode())
            self.assertFalse(listed["replayed"])
            service.interrupted_invocation_review_snapshot.assert_called_once_with(page=1, page_size=50)

            captured, body = WaitressWSGIAdapterTests._request(
                "/api/v1/actions/invocations/review", method="POST",
                headers=headers, body=json.dumps({
                    "operation": "acknowledge", "references": ["a" * 64],
                }).encode())
            self.assertTrue(captured["status"].startswith("200 "), body.decode())
            self.assertFalse(json.loads(body)["replayed"])
            service.acknowledge_interrupted_invocations.assert_called_once_with(["a" * 64])
            audit.assert_called_once()

    def test_invalid_operation_is_rejected_without_mutation(self):
        headers = {"Content-Type": "application/json"}
        runtime = Mock()
        runtime.native_action_service = Mock()
        with patch.object(webapp, "WEB_AUTH_MODE", "lan"), \
             patch.object(webapp, "RUNTIME", runtime):
            captured, body = WaitressWSGIAdapterTests._request(
                "/api/v1/actions/invocations/review", method="POST",
                headers=headers, body=json.dumps({"operation": "replay"}).encode())
        self.assertTrue(captured["status"].startswith("400 "), body.decode())
        runtime.native_action_service.acknowledge_interrupted_invocations.assert_not_called()


    def test_list_accepts_pagination_and_rejects_out_of_range_values(self):
        headers = {"Content-Type": "application/json"}
        service = Mock()
        service.interrupted_invocation_review_snapshot.return_value = {
            "status": "healthy", "records": [], "page": 2, "page_size": 25,
            "total": 60, "has_more": True, "replayed": False,
        }
        def validate_review_page(*, page, page_size):
            if (isinstance(page, bool) or not isinstance(page, int) or page < 1
                    or isinstance(page_size, bool) or not isinstance(page_size, int)
                    or not 1 <= page_size <= 100):
                raise ValueError("Invalid review page.")
            return service.interrupted_invocation_review_snapshot.return_value
        service.interrupted_invocation_review_snapshot.side_effect = validate_review_page
        runtime = Mock()
        runtime.native_action_service = service
        with patch.object(webapp, "WEB_AUTH_MODE", "lan"), \
             patch.object(webapp, "RUNTIME", runtime):
            captured, body = WaitressWSGIAdapterTests._request(
                "/api/v1/actions/invocations/review", method="POST",
                headers=headers, body=json.dumps({
                    "operation": "list", "page": 2, "page_size": 25,
                }).encode())
            self.assertTrue(captured["status"].startswith("200 "), body.decode())
            self.assertEqual(json.loads(body)["page"], 2)
            service.interrupted_invocation_review_snapshot.assert_called_once_with(
                page=2, page_size=25)

            captured, body = WaitressWSGIAdapterTests._request(
                "/api/v1/actions/invocations/review", method="POST",
                headers=headers, body=json.dumps({
                    "operation": "list", "page": True, "page_size": 25,
                }).encode())
            self.assertTrue(captured["status"].startswith("400 "), body.decode())


    def test_stale_review_cursor_returns_conflict(self):
        headers = {"Content-Type": "application/json"}
        service = Mock()
        service.interrupted_invocation_review_snapshot.side_effect = ValueError(
            "Review records changed while browsing; refresh the list to continue."
        )
        runtime = Mock()
        runtime.native_action_service = service
        with patch.object(webapp, "WEB_AUTH_MODE", "lan"), patch.object(webapp, "RUNTIME", runtime):
            captured, body = WaitressWSGIAdapterTests._request(
                "/api/v1/actions/invocations/review", method="POST",
                headers=headers, body=json.dumps({
                    "operation": "list", "page_size": 25,
                    "cursor": "4|2026-12-26T10:00:00Z|" + "a" * 64,
                }).encode())
        self.assertTrue(captured["status"].startswith("409 "), body.decode())
        self.assertFalse(json.loads(body)["replayed"])

    def test_invocation_review_ui_discloses_activity_audit_failure(self):
        script = (Path(webapp.__file__).parent / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn('result.audit_recorded===false', script)
        self.assertIn('activity audit unavailable; operator review is still saved.', script)

    def test_history_clear_ui_discloses_activity_audit_failure(self):
        script = (Path(webapp.__file__).parent / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn('result.audit_recorded===false&&historyStatus', script)
        self.assertIn('History cleared; activity audit unavailable.', script)

    def test_history_clear_remains_successful_when_activity_audit_fails(self):
        headers = {"Content-Type": "application/json"}
        history = Mock()
        history.clear.return_value = 12
        with patch.object(webapp, "WEB_AUTH_MODE", "lan"), \
             patch.object(webapp, "ACTION_EXECUTION_HISTORY", history), \
             patch.object(webapp, "append_audit_event", side_effect=OSError("audit unavailable")), \
             patch.object(webapp.LOG, "exception") as log_exception:
            captured, body = WaitressWSGIAdapterTests._request(
                "/api/v1/actions/history/clear", method="POST",
                headers=headers, body=json.dumps({"expected_revision": 11}).encode())
        self.assertTrue(captured["status"].startswith("200 "), body.decode())
        self.assertEqual(json.loads(body), {
            "cleared": True, "revision": 12, "audit_recorded": False,
        })
        history.clear.assert_called_once_with(expected_revision=11)
        log_exception.assert_called_once()

    def test_pending_cancel_remains_successful_when_activity_audit_fails(self):
        headers = {"Content-Type": "application/json"}
        service = Mock()
        service.cancel.return_value = True
        runtime = Mock()
        runtime.native_action_service = service
        with patch.object(webapp, "WEB_AUTH_MODE", "lan"), \
             patch.object(webapp, "RUNTIME", runtime), \
             patch.object(webapp, "append_audit_event", side_effect=OSError("audit unavailable")), \
             patch.object(webapp.LOG, "exception") as log_exception:
            captured, body = WaitressWSGIAdapterTests._request(
                "/api/v1/actions/pending/cancel", method="POST",
                headers=headers, body=json.dumps({"job_id": "job-123"}).encode())
        self.assertTrue(captured["status"].startswith("200 "), body.decode())
        self.assertEqual(json.loads(body), {"cancelled": True, "audit_recorded": False})
        service.cancel.assert_called_once_with("job-123")
        log_exception.assert_called_once()

    def test_pending_cancel_reports_activity_audit_success(self):
        headers = {"Content-Type": "application/json"}
        service = Mock()
        service.cancel.return_value = True
        runtime = Mock()
        runtime.native_action_service = service
        with patch.object(webapp, "WEB_AUTH_MODE", "lan"), \
             patch.object(webapp, "RUNTIME", runtime), \
             patch.object(webapp, "append_audit_event"):
            captured, body = WaitressWSGIAdapterTests._request(
                "/api/v1/actions/pending/cancel", method="POST",
                headers=headers, body=json.dumps({"job_id": "job-123"}).encode())
        self.assertTrue(captured["status"].startswith("200 "), body.decode())
        self.assertEqual(json.loads(body), {"cancelled": True, "audit_recorded": True})

    def test_acknowledgement_remains_successful_when_activity_audit_fails(self):
        headers = {"Content-Type": "application/json"}
        service = Mock()
        service.acknowledge_interrupted_invocations.return_value = {
            "acknowledged_count": 1, "revision": 6,
            "replayed": False, "state_changed": True,
        }
        runtime = Mock()
        runtime.native_action_service = service
        with patch.object(webapp, "WEB_AUTH_MODE", "lan"), \
             patch.object(webapp, "RUNTIME", runtime), \
             patch.object(webapp, "append_audit_event", side_effect=OSError("audit unavailable")), \
             patch.object(webapp.LOG, "exception") as log_exception:
            captured, body = WaitressWSGIAdapterTests._request(
                "/api/v1/actions/invocations/review", method="POST",
                headers=headers, body=json.dumps({
                    "operation": "acknowledge", "references": ["a" * 64],
                }).encode())
        self.assertTrue(captured["status"].startswith("200 "), body.decode())
        result = json.loads(body)
        self.assertEqual(result["acknowledged_count"], 1)
        self.assertFalse(result["audit_recorded"])
        self.assertFalse(result["replayed"])
        service.acknowledge_interrupted_invocations.assert_called_once_with(["a" * 64])
        log_exception.assert_called_once()

    def test_acknowledgement_with_disabled_journal_returns_service_unavailable(self):
        headers = {"Content-Type": "application/json"}
        service = Mock()
        service.acknowledge_interrupted_invocations.side_effect = RuntimeError(
            "Durable invocation journal is unavailable."
        )
        runtime = Mock()
        runtime.native_action_service = service
        with patch.object(webapp, "WEB_AUTH_MODE", "lan"), patch.object(webapp, "RUNTIME", runtime):
            captured, body = WaitressWSGIAdapterTests._request(
                "/api/v1/actions/invocations/review", method="POST",
                headers=headers, body=json.dumps({
                    "operation": "acknowledge", "references": ["a" * 64],
                }).encode())
        self.assertTrue(captured["status"].startswith("503 "), body.decode())
        self.assertFalse(json.loads(body)["replayed"])

    def test_list_forwards_stable_cursor_and_rejects_mixed_offset_parameters(self):
        headers = {"Content-Type": "application/json"}
        service = Mock()
        service.interrupted_invocation_review_snapshot.return_value = {
            "status": "healthy", "records": [], "page": None, "page_size": 25,
            "total": 70, "has_more": True, "next_cursor": "4|2026-12-26T10:00:00Z|" + "b" * 64,
            "replayed": False,
        }
        runtime = Mock()
        runtime.native_action_service = service
        with patch.object(webapp, "WEB_AUTH_MODE", "lan"), \
             patch.object(webapp, "RUNTIME", runtime):
            captured, body = WaitressWSGIAdapterTests._request(
                "/api/v1/actions/invocations/review", method="POST",
                headers=headers, body=json.dumps({
                    "operation": "list", "page_size": 25,
                    "cursor": "4|2026-12-26T10:00:00Z|" + "a" * 64,
                }).encode())
            self.assertTrue(captured["status"].startswith("200 "), body.decode())
            service.interrupted_invocation_review_snapshot.assert_called_once_with(
                page=1, page_size=25, cursor="4|2026-12-26T10:00:00Z|" + "a" * 64)

            captured, body = WaitressWSGIAdapterTests._request(
                "/api/v1/actions/invocations/review", method="POST",
                headers=headers, body=json.dumps({
                    "operation": "list", "page": 2, "cursor": "4|2026-12-26T10:00:00Z|" + "a" * 64,
                }).encode())
            self.assertTrue(captured["status"].startswith("400 "), body.decode())


class TwitchEventSubOverflowRecoveryEndpointFailureTests(unittest.TestCase):
    def _server(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), webapp.Handler)
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.addCleanup(worker.join, 2)
        return f"http://127.0.0.1:{server.server_port}"

    def test_sanitized_provider_failure_returns_service_unavailable(self):
        base = self._server()
        runtime = Mock()
        runtime.recover_native_twitch_overflowed_redemptions.return_value = {
            "checked": 0, "recovered": 0, "reason": "recovery_failed",
        }
        original = webapp.RUNTIME
        webapp.RUNTIME = runtime
        try:
            request = urllib.request.Request(
                base + "/api/v1/twitch/eventsub/recover-overflowed-redemptions",
                data=b"{}", method="POST",
                headers={
                    "Authorization": "Bearer " + webapp.TOKEN,
                    "Content-Type": "application/json",
                },
            )
            with patch.object(webapp, "WEB_AUTH_MODE", "token"):
                with self.assertRaises(urllib.error.HTTPError) as caught:
                    urllib.request.urlopen(request, timeout=2)
            self.assertEqual(caught.exception.code, 503)
            payload = json.loads(caught.exception.read())
            self.assertEqual(payload["reason"], "recovery_failed")
            self.assertNotIn("traceback", json.dumps(payload).lower())
            runtime.recover_native_twitch_overflowed_redemptions.assert_called_once_with()
        finally:
            webapp.RUNTIME = original


class TwitchEventSubDiagnosticsEndpointTests(unittest.TestCase):
    def _server(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), webapp.Handler)
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.addCleanup(worker.join, 2)
        return f"http://127.0.0.1:{server.server_port}"

    def _get(self, base):
        request = urllib.request.Request(
            base + "/api/v1/twitch/eventsub/diagnostics",
            headers={"Authorization": "Bearer " + webapp.TOKEN},
        )
        with urllib.request.urlopen(request, timeout=2) as response:
            return response.status, json.loads(response.read())

    def test_requires_dashboard_authentication(self):
        base = self._server()
        with patch.object(webapp, "WEB_AUTH_MODE", "token"):
            with self.assertRaises(urllib.error.HTTPError) as caught:
                urllib.request.urlopen(base + "/api/v1/twitch/eventsub/diagnostics", timeout=2)
        self.assertEqual(caught.exception.code, 401)

    def test_returns_runtime_recovery_summary_without_pagination_cursor(self):
        base = self._server()
        runtime = Mock()
        runtime.native_twitch_eventsub_diagnostics.return_value = {
            "available": True,
            "state": "connected",
            "redemption_recovery": {
                "checkpoint_count": 2, "interrupted_count": 1, "resumed_count": 1,
                "rewards": [{
                    "reward_id": "reward-1", "first_seen": "2026-12-27T10:00:00Z",
                    "last_seen": "2026-12-27T10:05:00Z", "interrupted": True,
                }],
            },
        }
        original = webapp.RUNTIME
        webapp.RUNTIME = runtime
        try:
            with patch.object(webapp, "WEB_AUTH_MODE", "token"):
                status, payload = self._get(base)
            self.assertEqual(status, 200)
            self.assertEqual(payload["redemption_recovery"]["checkpoint_count"], 2)
            self.assertTrue(payload["redemption_recovery"]["rewards"][0]["interrupted"])
            self.assertNotIn("cursor", json.dumps(payload).lower())
        finally:
            webapp.RUNTIME = original

    def test_reports_inactive_runtime_without_failing(self):
        base = self._server()
        original = webapp.RUNTIME
        webapp.RUNTIME = None
        try:
            with patch.object(webapp, "WEB_AUTH_MODE", "token"):
                status, payload = self._get(base)
            self.assertEqual(status, 200)
            self.assertFalse(payload["available"])
            self.assertEqual(payload["redemption_recovery"]["checkpoint_count"], 0)
        finally:
            webapp.RUNTIME = original


    def test_actions_editor_exposes_paginated_native_twitch_recent_subscribers(self):
        from pathlib import Path
        root = Path(__file__).resolve().parents[1]
        html = (root / "web" / "index.html").read_text(encoding="utf-8")
        script = (root / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn('value="twitch.channel.recent_subscribers"', html)
        self.assertIn('step.type==="twitch.channel.recent_subscribers"', script)
        self.assertIn('channel:read:subscriptions', script)
        self.assertIn('first:pageSize', script)
        self.assertIn('twitchRecentSubscribers', script)



class SubscriptionViewerIdentityEditorTests(unittest.TestCase):
    def test_subscription_trigger_editor_exposes_viewer_identity_filters(self):
        from pathlib import Path
        source = (Path(__file__).resolve().parents[1] / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn('"Subscriber / gifter user ID (optional)","user_id"', source)
        self.assertIn('"Subscriber / gifter login (optional)","user_login"', source)
        self.assertIn('"user_id","user_login"].forEach(key', source)


class NativeChatSettingsTriggerEditorTests(unittest.TestCase):
    def test_chat_settings_trigger_editor_exposes_typed_mode_and_delay_filters(self):
        from pathlib import Path
        script = (Path(__file__).resolve().parents[1] / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn('trigger.type==="channel.chat_settings"', script)
        self.assertIn('"non_moderator_chat_delay"', script)
        self.assertIn('"non_moderator_chat_delay_duration_seconds"', script)
        self.assertIn("Non-moderator chat delay", script)
        self.assertIn("Matches only Twitch chat-settings update events", script)

class NativeChatModerationTriggerEditorTests(unittest.TestCase):
    def test_moderation_trigger_editors_expose_event_and_identity_filters(self):
        from pathlib import Path
        script = (Path(__file__).resolve().parents[1] / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        for trigger_type in ("channel.chat.message_moderation", "channel.chat.message_delete",
                             "channel.chat.clear", "channel.warning"):
            self.assertIn(trigger_type, script)
        for field in ("message_contains", "reason_contains", "target_user_id",
                      "target_user_login", "message_id", "event_types"):
            self.assertIn('"' + field + '"', script)
        self.assertIn("Native Twitch moderation EventSub filters", script)

 
class NativeUnbanRequestTriggerEditorTests(unittest.TestCase):
    def test_unban_request_editor_exposes_appeal_and_moderator_filters(self):
        from pathlib import Path
        script = (Path(__file__).resolve().parents[1] / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn('"channel.unban_request"].includes(trigger.type)', script)
        for field in ("resolution_contains", "moderator_user_id", "moderator_user_login"):
            self.assertIn('"' + field + '"', script)
        self.assertIn("Resolving moderator ID (optional)", script)
        self.assertIn("Resolving moderator login (optional)", script)

 
class NativeUnbanRequestEventTypeEditorTests(unittest.TestCase):
    def test_unban_request_editor_exposes_create_and_resolve_event_types(self):
        from pathlib import Path
        script = (Path(__file__).resolve().parents[1] / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn('"channel.unban_request.create","Appeal created"', script)
        self.assertIn('"channel.unban_request.resolve","Appeal resolved"', script)


    def test_trigger_catalogue_api_returns_template_field_metadata(self):
        source = (Path(webapp.__file__).parent / "webapp.py").read_text(encoding="utf-8")
        self.assertIn('self.send_json(200, {"triggers": get_trigger_catalogue()})', source)
        catalogue = webapp.get_trigger_catalogue()
        self.assertTrue(any(item.get("template_fields") for item in catalogue))
        guest_star = next(item for item in catalogue if item["type"] == "channel.guest_star")
        self.assertTrue(any(path == "event.guest_user_name" for path, _ in guest_star["template_fields"]))


class CommandSubscriptionReconciliationRequestTests(unittest.TestCase):
    def test_disconnected_runtime_does_not_schedule_discovery(self):
        runtime = Mock()
        runtime.connected.is_set.return_value = False
        with patch.object(webapp, "RUNTIME", runtime):
            self.assertFalse(webapp.request_command_subscription_reconciliation())
        runtime.refresh_capabilities.assert_not_called()

    def test_connected_runtime_schedules_discovery(self):
        runtime = Mock()
        runtime.connected.is_set.return_value = True
        with patch.object(webapp, "RUNTIME", runtime):
            self.assertTrue(webapp.request_command_subscription_reconciliation())
        runtime.refresh_capabilities.assert_called_once_with()

    def test_discovery_scheduling_failure_is_reported_without_raising(self):
        runtime = Mock()
        runtime.connected.is_set.return_value = True
        runtime.refresh_capabilities.side_effect = RuntimeError("thread unavailable")
        with patch.object(webapp, "RUNTIME", runtime), patch.object(webapp.LOG, "warning") as warning:
            self.assertFalse(webapp.request_command_subscription_reconciliation())
        warning.assert_called_once()


class TwitchRedemptionDeliveryRecoveryEndpointTests(unittest.TestCase):
    def setUp(self):
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), webapp.Handler)
        self.worker = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.worker.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.addCleanup(self.worker.join, 2)
        self.base = f"http://127.0.0.1:{self.server.server_port}"
        self.original_runtime = webapp.RUNTIME
        self.runtime = Mock()
        self.adapter = self.runtime.native_twitch_adapter
        webapp.RUNTIME = self.runtime
        self.addCleanup(setattr, webapp, "RUNTIME", self.original_runtime)

    def _post(self, payload, token=True):
        headers = {"Content-Type": "application/json"}
        if token:
            headers["Authorization"] = "Bearer " + webapp.TOKEN
        request = urllib.request.Request(
            self.base + "/api/v1/commands-redeems/redemptions",
            data=json.dumps(payload).encode(), headers=headers, method="POST",
        )
        with patch.object(webapp, "WEB_AUTH_MODE", "token"), patch.object(
            webapp, "append_audit_event"
        ) as audit:
            try:
                response = urllib.request.urlopen(request, timeout=2)
                return response.status, json.loads(response.read()), audit
            except urllib.error.HTTPError as error:
                return error.code, json.loads(error.read()), audit

    def test_retry_recovery_returns_sanitized_health_and_audits_aggregate_counts(self):
        self.adapter.retry_pending_redemption_recovery.return_value = {
            "pending": 2, "recovered": 3, "failed": 1,
            "failure_types": {"ValueError": 1},
        }
        status, body, audit = self._post({"action": "retry_recovery"})
        self.assertEqual(status, 200)
        self.assertTrue(body["retried"])
        self.assertEqual(body["recovery"]["pending"], 2)
        self.adapter.retry_pending_redemption_recovery.assert_called_once_with()
        audit.assert_called_once_with(
            "twitch_reward_redemption_delivery_recovery_retried",
            {"pending": 2, "recovered": 3, "failed": 1},
        )

    def test_retry_rejects_extra_fields_and_requires_authentication(self):
        status, body, _ = self._post({"action": "retry_recovery", "delivery_id": "private"})
        self.assertEqual(status, 400)
        self.assertIn("error", body)
        status, body, _ = self._post({"action": "retry_recovery"}, token=False)
        self.assertEqual(status, 401)
        self.adapter.retry_pending_redemption_recovery.assert_not_called()

    def test_retry_requires_connected_native_adapter(self):
        webapp.RUNTIME = Mock(native_twitch_adapter=None)
        status, body, _ = self._post({"action": "retry_recovery"})
        self.assertEqual(status, 503)
        self.assertIn("error", body)



class TwitchRedemptionDeliveryRecoveryDashboardTests(unittest.TestCase):
    def test_health_panel_validates_and_renders_delivery_recovery_retry(self):
        root = Path(__file__).resolve().parents[1]
        script = (root / "web" / "assets" / "js" / "native-twitch-health.js").read_text(encoding="utf-8")
        self.assertIn("redemption_delivery_recovery", script)
        self.assertIn("Pending redemption deliveries", script)
        self.assertIn("Failure categories", script)
        self.assertIn("Retry pending redemption deliveries", script)
        self.assertIn('JSON.stringify({ action: "retry_recovery" })', script)
        self.assertIn('!Number.isSafeInteger(snapshot.pending)', script)
        self.assertIn('(snapshot.pending !== null && !Number.isSafeInteger(snapshot.pending))', script)
        self.assertIn("failure_types", script)

class CommandRedeemSafeRetryProfileRefreshApiTests(unittest.TestCase):
    def test_safe_retry_uses_latest_saved_profile_for_the_retained_event(self):
        source = (Path(webapp.__file__).parent / "webapp.py").read_text(encoding="utf-8")
        start = source.index('if self.path == "/api/v1/commands-redeems/retry-safe-delivery":')
        end = source.index('if self.path == "/api/v1/commands-redeems/profile/state":', start)
        route = source[start:end]
        self.assertIn("dispatch.safe_retry_candidate(event_id)", route)
        self.assertNotIn("dispatch.safe_retry_candidates(limit=100)", route)
        self.assertIn("COMMAND_REDEEM_PROFILE_STORE.get(", route)
        self.assertIn("raw_profile=current_profile", route)
        self.assertIn("profile no longer exists", route)
        self.assertIn("could not be loaded for safe recovery", route)

    def test_safe_retry_rejects_multibyte_event_id_over_utf8_limit(self):
        source = (Path(webapp.__file__).parent / "webapp.py").read_text(encoding="utf-8")
        start = source.index('if self.path == "/api/v1/commands-redeems/retry-safe-delivery":')
        end = source.index('if self.path == "/api/v1/commands-redeems/profile/state":', start)
        route = source[start:end]
        byte_limit = route.index('len(event_id.encode("utf-8", errors="strict")) > 256')
        lookup = route.index("dispatch.safe_retry_candidate(event_id)")
        self.assertLess(byte_limit, lookup)

    def test_safe_retry_rejects_surrogate_event_id_before_dispatch_lookup(self):
        source = (Path(webapp.__file__).parent / "webapp.py").read_text(encoding="utf-8")
        start = source.index('if self.path == "/api/v1/commands-redeems/retry-safe-delivery":')
        end = source.index('if self.path == "/api/v1/commands-redeems/profile/state":', start)
        route = source[start:end]
        validation = route.index("0xD800 <= ord(char) <= 0xDFFF")
        lookup = route.index("dispatch.safe_retry_candidate(event_id)")
        self.assertLess(validation, lookup)

    def test_safe_retry_does_not_replay_when_saved_profile_was_deleted(self):
        source = (Path(webapp.__file__).parent / "webapp.py").read_text(encoding="utf-8")
        start = source.index('if self.path == "/api/v1/commands-redeems/retry-safe-delivery":')
        end = source.index('if self.path == "/api/v1/commands-redeems/profile/state":', start)
        route = source[start:end]
        missing_profile = route.index("if current_profile is None:")
        retry_call = route.index("dispatch.retry_safe_delivery(")
        self.assertLess(missing_profile, retry_call)
        self.assertIn('"outcome": "profile_not_found"', route[missing_profile:retry_call])
