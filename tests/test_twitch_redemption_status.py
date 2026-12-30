"""Tests for durable Twitch redemption status synchronization."""
import os
import tempfile
import unittest
from pathlib import Path

from twitch_redemption_status import TwitchRedemptionStatusStore


class TwitchRedemptionStatusStoreTests(unittest.TestCase):
    def test_redemption_ids_require_printable_ascii_tokens(self):
        for redemption_id in ("rédeem", "redemption id", "redemption\\nforged", "x" * 257):
            with self.subTest(redemption_id=redemption_id):
                with self.assertRaisesRegex(ValueError, "redemption identity"):
                    TwitchRedemptionStatusStore.validate_creation(
                        broadcaster_id="123", redemption_id=redemption_id,
                        reward_id="456", status="unfulfilled",
                        delivery_id="delivery-1", created_at="",
                    )
                with self.assertRaisesRegex(ValueError, "redemption identity"):
                    TwitchRedemptionStatusStore.validate_update(
                        broadcaster_id="123", redemption_id=redemption_id,
                        reward_id="456", status="fulfilled",
                        delivery_id="delivery-2", updated_at="",
                    )

    def test_timestamp_validation_enforces_rfc3339_for_durable_state(self):
        for timestamp in (
            "2026-12-26 12:00:00Z", "2026-W52-1T12:00:00Z",
            "2026-12-26T12:00:00+01:00:30", "2026-12-26t12:00:00Z",
            "2026-12-26T12:00:00z", "2026-12-26T12:00Z",
            "2026-13-26T12:00:00Z",
        ):
            with self.subTest(timestamp=timestamp):
                self.assertFalse(TwitchRedemptionStatusStore._valid_timestamp(timestamp))
        for timestamp in ("", "2026-12-26T12:00:00Z",
                          "2026-12-26T12:00:00.123456+01:00"):
            with self.subTest(valid_timestamp=timestamp):
                self.assertTrue(TwitchRedemptionStatusStore._valid_timestamp(timestamp))

    def test_timestamp_ordering_ignores_non_rfc3339_iso_extensions(self):
        compare = TwitchRedemptionStatusStore._compare_timestamps
        for timestamp in (
            "2026-12-26 12:00:00Z", "2026-W52-1T12:00:00Z",
            "2026-12-26t12:00:00Z", "2026-12-26T12:00:00z",
            "2026-12-26T12:00:00+01:00:30",
        ):
            with self.subTest(timestamp=timestamp):
                self.assertIsNone(compare(timestamp, "2026-12-26T12:00:00Z"))
                self.assertIsNone(compare("2026-12-26T12:00:00Z", timestamp))
        self.assertEqual(compare(
            "2026-12-26T12:00:01.100Z", "2026-12-26T12:00:01.000Z",
        ), 1)

    def test_timestamp_ordering_preserves_fractional_precision_beyond_microseconds(self):
        compare = TwitchRedemptionStatusStore._compare_timestamps
        self.assertEqual(compare(
            "2026-12-26T12:00:00.123456789Z",
            "2026-12-26T12:00:00.123456788Z",
        ), 1)
        self.assertEqual(compare(
            "2026-12-26T13:00:00.123456789+01:00",
            "2026-12-26T12:00:00.123456788Z",
        ), 1)
        self.assertEqual(compare(
            "2026-12-26T12:00:00.123456000Z",
            "2026-12-26T12:00:00.123456Z",
        ), 0)

    def test_corrupt_persisted_timestamp_using_iso_extension_is_rejected(self):
        import json
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "state.json"
            path.write_text(json.dumps({
                "schema_version": 6, "revision": 1,
                "redemptions": {"123:r-1": {
                    "reward_id": "456", "status": "fulfilled",
                    "updated_at": "2026-12-26 12:00:00Z",
                }},
                "deliveries": [], "pending": {}, "reconcile_pending": None,
                "reconcile_cursors": {}, "reconcile_last_reward_id": None,
                "overflow_last_reward_id": None,
            }), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Redemption status record"):
                TwitchRedemptionStatusStore(path).snapshot()

    def test_timestamps_reject_non_ascii_and_control_characters(self):
        for timestamp in ("２０２６-12-26T12:00:00Z", "2026-12-26T12:00:00Z😀",
                          "2026-12-26T12:00:00Z\\n"):
            with self.subTest(timestamp=timestamp):
                with self.assertRaisesRegex(ValueError, "timestamp"):
                    TwitchRedemptionStatusStore.validate_update(
                        broadcaster_id="123", redemption_id="r-1",
                        reward_id="456", status="fulfilled",
                        delivery_id="delivery-time", updated_at=timestamp,
                    )

    def test_pending_delivery_journal_survives_restart_and_can_be_cleared(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "state.json"
            store = TwitchRedemptionStatusStore(path)
            store.stage_pending_delivery(
                kind="creation", broadcaster_id="123", redemption_id="r-pending",
                reward_id="456", status="unfulfilled", delivery_id="delivery-pending",
                updated_at="2026-12-26T12:00:00Z",
            )
            restarted = TwitchRedemptionStatusStore(path)
            self.assertEqual(restarted.pending_deliveries()["delivery-pending"], {
                "kind": "creation", "broadcaster_id": "123",
                "redemption_id": "r-pending", "reward_id": "456",
                "status": "unfulfilled", "updated_at": "2026-12-26T12:00:00Z",
            })
            self.assertTrue(restarted.clear_pending_delivery("delivery-pending"))
            self.assertFalse(restarted.clear_pending_delivery("delivery-pending"))
            self.assertEqual(restarted.pending_deliveries(), {})

    def test_schema_v1_state_migrates_with_empty_pending_journal(self):
        import json
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "state.json"
            path.write_text(json.dumps({
                "schema_version": 1, "revision": 2, "redemptions": {},
                "deliveries": ["old-delivery"],
            }), encoding="utf-8")
            store = TwitchRedemptionStatusStore(path)
            self.assertEqual(store.pending_deliveries(), {})
            self.assertTrue(store.has_delivery("old-delivery"))

    def test_corrupt_pending_journal_kind_is_rejected_as_invalid_state(self):
        import json
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "state.json"
            path.write_text(json.dumps({
                "schema_version": 2, "revision": 1, "redemptions": {},
                "deliveries": [],
                "pending": {"delivery": {
                    "kind": [], "broadcaster_id": "123", "redemption_id": "r",
                    "reward_id": "456", "status": "unfulfilled", "updated_at": "",
                }},
            }), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "state is invalid|Pending redemption"):
                TwitchRedemptionStatusStore(path).pending_deliveries()

    def test_reconciliation_cursor_and_checkpoint_survive_restart_together(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "state.json"
            store = TwitchRedemptionStatusStore(path)
            store.save_reconciliation_checkpoint(
                reward_id="456", redemption_ids=["r-10", "r-11"],
                next_offset=12,
            )
            restarted = TwitchRedemptionStatusStore(path)
            self.assertEqual(restarted.reconciliation_cursor("456"), 12)
            self.assertEqual(restarted.reconciliation_checkpoint(), {
                "reward_id": "456", "redemption_ids": ["r-10", "r-11"],
            })
            restarted.clear_reconciliation_checkpoint()
            self.assertEqual(restarted.reconciliation_cursor("456"), 12)

    def test_schema_v4_migrates_with_empty_last_reward_cursor(self):
        import json
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "state.json"
            path.write_text(json.dumps({
                "schema_version": 4, "revision": 9, "redemptions": {},
                "deliveries": [], "pending": {}, "reconcile_pending": None,
                "reconcile_cursors": {},
            }), encoding="utf-8")
            store = TwitchRedemptionStatusStore(path)
            self.assertIsNone(store.reconciliation_last_reward_id())
            store.save_reconciliation_checkpoint(
                reward_id="456", redemption_ids=["reward-cursor"],
                last_reward_id="456",
            )
            restarted = TwitchRedemptionStatusStore(path)
            self.assertEqual(restarted.reconciliation_last_reward_id(), "456")

    def test_overflow_recovery_reward_cursor_survives_restart(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "state.json"
            store = TwitchRedemptionStatusStore(path)
            self.assertIsNone(store.overflow_recovery_last_reward_id())
            store.save_overflow_recovery_last_reward_id("789")
            restarted = TwitchRedemptionStatusStore(path)
            self.assertEqual(restarted.overflow_recovery_last_reward_id(), "789")
            restarted.save_overflow_recovery_last_reward_id("456")
            self.assertEqual(
                TwitchRedemptionStatusStore(path).overflow_recovery_last_reward_id(),
                "456",
            )

    def test_schema_v5_migrates_with_empty_overflow_recovery_cursor(self):
        import json
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "state.json"
            path.write_text(json.dumps({
                "schema_version": 5, "revision": 9, "redemptions": {},
                "deliveries": [], "pending": {}, "reconcile_pending": None,
                "reconcile_cursors": {}, "reconcile_last_reward_id": "456",
            }), encoding="utf-8")
            store = TwitchRedemptionStatusStore(path)
            self.assertEqual(store.reconciliation_last_reward_id(), "456")
            self.assertIsNone(store.overflow_recovery_last_reward_id())

    def test_schema_v3_migrates_with_empty_reconciliation_cursors(self):
        import json
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "state.json"
            path.write_text(json.dumps({
                "schema_version": 3, "revision": 8, "redemptions": {},
                "deliveries": [], "pending": {}, "reconcile_pending": None,
            }), encoding="utf-8")
            store = TwitchRedemptionStatusStore(path)
            self.assertEqual(store.reconciliation_cursor("456"), 0)

    def test_reconciliation_checkpoint_survives_restart_and_clears(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "state.json"
            store = TwitchRedemptionStatusStore(path)
            store.save_reconciliation_checkpoint(
                reward_id="456", redemption_ids=["r-1", "r-2"],
            )
            restarted = TwitchRedemptionStatusStore(path)
            self.assertEqual(restarted.reconciliation_checkpoint(), {
                "reward_id": "456", "redemption_ids": ["r-1", "r-2"],
            })
            self.assertTrue(restarted.clear_reconciliation_checkpoint())
            self.assertFalse(restarted.clear_reconciliation_checkpoint())
            self.assertIsNone(restarted.reconciliation_checkpoint())

    def test_schema_v2_migrates_to_reconciliation_checkpoint_schema(self):
        import json
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "state.json"
            path.write_text(json.dumps({
                "schema_version": 2, "revision": 3, "redemptions": {},
                "deliveries": [], "pending": {},
            }), encoding="utf-8")
            store = TwitchRedemptionStatusStore(path)
            self.assertIsNone(store.reconciliation_checkpoint())

    def test_creation_tracking_is_deduplicated_and_reconcilable(self):
        with tempfile.TemporaryDirectory() as directory:
            store = TwitchRedemptionStatusStore(Path(directory) / "state.json")
            args = dict(broadcaster_id="123", redemption_id="r-1", reward_id="456",
                        status="unfulfilled", delivery_id="add-1",
                        created_at="2026-12-26T12:00:00Z")
            self.assertEqual(store.record_creation(**args), "recorded")
            self.assertEqual(store.record_creation(**args), "duplicate")
            self.assertEqual(store.tracked(status="unfulfilled"), [{
                "broadcaster_id": "123", "redemption_id": "r-1",
                "reward_id": "456", "status": "unfulfilled",
                "updated_at": "2026-12-26T12:00:00Z",
            }])
            self.assertEqual(store.snapshot()["revision"], 1)

    def test_creation_tracking_rejects_terminal_or_unknown_statuses_without_claiming_delivery(self):
        with tempfile.TemporaryDirectory() as directory:
            store = TwitchRedemptionStatusStore(Path(directory) / "state.json")
            base = dict(
                broadcaster_id="123", redemption_id="r-creation",
                reward_id="456", delivery_id="creation-status-test",
                created_at="2026-12-26T12:00:00Z",
            )
            for status in ("fulfilled", "canceled", "unknown", "UNFULFILLED", ""):
                with self.subTest(status=status):
                    with self.assertRaises(ValueError):
                        store.record_creation(**base, status=status)
                    self.assertFalse(store.has_delivery(base["delivery_id"]))
                    self.assertEqual(store.get("123", "r-creation"), None)
            self.assertEqual(store.record_creation(**base, status="unfulfilled"), "recorded")

    def test_status_update_survives_restart_and_duplicate_delivery_is_ignored(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "redemptions.json"
            store = TwitchRedemptionStatusStore(path)
            args = dict(broadcaster_id="123", redemption_id="opaque-redemption",
                        reward_id="456", status="fulfilled",
                        delivery_id="eventsub-delivery-1",
                        updated_at="2026-12-26T10:00:00Z")
            self.assertEqual(store.apply_update(**args), "applied")
            restarted = TwitchRedemptionStatusStore(path)
            self.assertEqual(restarted.get("123", "opaque-redemption"), {
                "reward_id": "456", "status": "fulfilled",
                "updated_at": "2026-12-26T10:00:00Z",
            })
            self.assertEqual(restarted.apply_update(**args), "duplicate")
            self.assertEqual(restarted.snapshot()["revision"], 1)

    def test_canceled_transition_is_persisted(self):
        with tempfile.TemporaryDirectory() as directory:
            store = TwitchRedemptionStatusStore(Path(directory) / "state.json")
            common = dict(broadcaster_id="123", redemption_id="r-1",
                          reward_id="456", updated_at="")
            self.assertEqual(store.apply_update(
                **common, status="fulfilled", delivery_id="delivery-a"), "applied")
            self.assertEqual(store.apply_update(
                **common, status="canceled", delivery_id="delivery-b"), "applied")
            self.assertEqual(store.get("123", "r-1")["status"], "canceled")

    def test_recovered_pending_update_cannot_regress_newer_status(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "redemptions.json"
            store = TwitchRedemptionStatusStore(path)
            common = {
                "broadcaster_id": "123", "redemption_id": "recovery-order",
                "reward_id": "456",
            }
            self.assertEqual(store.apply_update(
                **common, status="canceled", delivery_id="eventsub-newer",
                updated_at="2026-12-26T12:05:00Z",
            ), "applied")
            store.stage_pending_delivery(
                kind="update", **common, status="fulfilled",
                delivery_id="eventsub-older",
                updated_at="2026-12-26T12:04:00Z",
            )

            restarted = TwitchRedemptionStatusStore(path)
            recovery = restarted.recover_pending_deliveries(limit=10)
            self.assertEqual(recovery["results"], ["stale"])
            self.assertNotIn("eventsub-older", str(recovery))
            self.assertEqual(restarted.get("123", "recovery-order"), {
                "reward_id": "456", "status": "canceled",
                "updated_at": "2026-12-26T12:05:00Z",
            })
            self.assertTrue(restarted.has_delivery("eventsub-older"))
            self.assertEqual(restarted.pending_deliveries(), {})

    def test_out_of_order_eventsub_update_cannot_regress_newer_status(self):
        with tempfile.TemporaryDirectory() as directory:
            store = TwitchRedemptionStatusStore(Path(directory) / "state.json")
            common = dict(broadcaster_id="123", redemption_id="r-1", reward_id="456")
            self.assertEqual(store.apply_update(
                **common, status="canceled", delivery_id="newer",
                updated_at="2026-12-26T12:05:00Z"), "applied")
            self.assertEqual(store.apply_update(
                **common, status="fulfilled", delivery_id="older",
                updated_at="2026-12-26T12:04:00Z"), "stale")
            self.assertEqual(store.get("123", "r-1"), {
                "reward_id": "456", "status": "canceled",
                "updated_at": "2026-12-26T12:05:00Z",
            })
            self.assertEqual(store.apply_update(
                **common, status="fulfilled", delivery_id="older"), "duplicate")
            self.assertEqual(store.snapshot()["revision"], 2)

    def test_invalid_identity_and_reward_reassignment_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            store = TwitchRedemptionStatusStore(Path(directory) / "state.json")
            with self.assertRaises(ValueError):
                store.apply_update(broadcaster_id="123", redemption_id=" r ",
                                   reward_id="456", status="fulfilled",
                                   delivery_id="d")
            store.apply_update(broadcaster_id="123", redemption_id="r",
                               reward_id="456", status="fulfilled", delivery_id="d1")
            with self.assertRaises(ValueError):
                store.apply_update(broadcaster_id="123", redemption_id="r",
                                   reward_id="789", status="canceled", delivery_id="d2")

    def test_helix_batch_is_atomic_when_later_record_has_wrong_reward(self):
        with tempfile.TemporaryDirectory() as directory:
            store = TwitchRedemptionStatusStore(Path(directory) / "state.json")
            for redemption_id, reward_id in (("batch-first", "456"), ("batch-second", "789")):
                store.apply_update(
                    broadcaster_id="123", redemption_id=redemption_id,
                    reward_id=reward_id, status="unfulfilled",
                    delivery_id="seed-" + redemption_id,
                )
            before_revision = store.snapshot()["revision"]
            with self.assertRaisesRegex(ValueError, "reward identity changed"):
                store.reconcile_status_batch(
                    broadcaster_id="123", reward_id="456",
                    records=[
                        {"redemption_id": "batch-first", "status": "fulfilled",
                         "updated_at": "2026-12-26T12:00:00Z"},
                        {"redemption_id": "batch-second", "status": "fulfilled",
                         "updated_at": "2026-12-26T12:00:00Z"},
                    ],
                )
            self.assertEqual(store.get("123", "batch-first")["status"], "unfulfilled")
            self.assertEqual(store.get("123", "batch-second")["status"], "unfulfilled")
            self.assertEqual(store.snapshot()["revision"], before_revision)

    def test_helix_batch_rejects_unparseable_observation_timestamps_atomically(self):
        with tempfile.TemporaryDirectory() as directory:
            store = TwitchRedemptionStatusStore(Path(directory) / "state.json")
            store.apply_update(
                broadcaster_id="123", redemption_id="batch-time",
                reward_id="456", status="unfulfilled",
                delivery_id="seed-batch-time",
            )
            before = store.snapshot()
            for timestamp in ("not-a-timestamp", "2026-12-26T12:00:00", "2026-99-99T12:00:00Z"):
                with self.subTest(timestamp=timestamp):
                    with self.assertRaisesRegex(ValueError, "batch record"):
                        store.reconcile_status_batch(
                            broadcaster_id="123", reward_id="456",
                            records=[{"redemption_id": "batch-time",
                                      "status": "fulfilled", "updated_at": timestamp}],
                        )
                    self.assertEqual(store.snapshot(), before)
                    self.assertEqual(store.get("123", "batch-time")["status"], "unfulfilled")

    def test_helix_batch_commits_all_valid_statuses_in_one_revision(self):
        with tempfile.TemporaryDirectory() as directory:
            store = TwitchRedemptionStatusStore(Path(directory) / "state.json")
            for redemption_id in ("batch-a", "batch-b"):
                store.apply_update(
                    broadcaster_id="123", redemption_id=redemption_id,
                    reward_id="456", status="unfulfilled",
                    delivery_id="seed-" + redemption_id,
                )
            before_revision = store.snapshot()["revision"]
            outcomes = store.reconcile_status_batch(
                broadcaster_id="123", reward_id="456",
                records=[
                    {"redemption_id": "batch-a", "status": "fulfilled",
                     "updated_at": "2026-12-26T12:00:00Z"},
                    {"redemption_id": "batch-b", "status": "canceled",
                     "updated_at": "2026-12-26T12:00:00Z"},
                ],
            )
            self.assertEqual(outcomes, [
                ("batch-a", "reconciled"), ("batch-b", "reconciled"),
            ])
            self.assertEqual(store.snapshot()["revision"], before_revision + 1)
            self.assertEqual(store.get("123", "batch-a")["status"], "fulfilled")
            self.assertEqual(store.get("123", "batch-b")["status"], "canceled")

    def test_helix_reconciliation_updates_only_known_redemptions(self):
        with tempfile.TemporaryDirectory() as directory:
            store = TwitchRedemptionStatusStore(Path(directory) / "state.json")
            store.apply_update(broadcaster_id="123", redemption_id="r-1",
                               reward_id="456", status="fulfilled", delivery_id="d1")
            self.assertEqual(len(store.tracked()), 1)
            self.assertEqual(store.reconcile_status(
                broadcaster_id="123", redemption_id="r-1", reward_id="456",
                status="canceled", updated_at="2026-12-26T12:00:00+00:00"),
                "reconciled")
            self.assertEqual(store.get("123", "r-1")["status"], "canceled")
            self.assertEqual(store.reconcile_status(
                broadcaster_id="123", redemption_id="r-1", reward_id="456",
                status="canceled", updated_at="later-observation"), "unchanged")
            self.assertEqual(store.reconcile_status(
                broadcaster_id="123", redemption_id="unknown", reward_id="456",
                status="fulfilled", updated_at="now"), "unknown")

    def test_stale_helix_reconciliation_cannot_overwrite_newer_eventsub_update(self):
        with tempfile.TemporaryDirectory() as directory:
            store = TwitchRedemptionStatusStore(Path(directory) / "state.json")
            store.apply_update(
                broadcaster_id="123", redemption_id="r-1", reward_id="456",
                status="canceled", delivery_id="eventsub-newer",
                updated_at="2026-12-26T12:05:00Z",
            )
            self.assertEqual(store.reconcile_status(
                broadcaster_id="123", redemption_id="r-1", reward_id="456",
                status="fulfilled", updated_at="2026-12-26T12:04:00Z",
            ), "stale")
            self.assertEqual(store.get("123", "r-1")["status"], "canceled")
            self.assertEqual(store.snapshot()["revision"], 1)

    def test_unparseable_timestamp_cannot_overwrite_known_ordered_state(self):
        with tempfile.TemporaryDirectory() as directory:
            store = TwitchRedemptionStatusStore(Path(directory) / "state.json")
            common = dict(broadcaster_id="123", redemption_id="r-1", reward_id="456")
            store.apply_update(**common, status="canceled", delivery_id="known",
                               updated_at="2026-12-26T13:05:00+01:00")
            self.assertEqual(store.apply_update(
                **common, status="fulfilled", delivery_id="unparseable",
                updated_at="not-a-timestamp"), "unordered")
            self.assertEqual(store.reconcile_status(
                **common, status="fulfilled", updated_at="not-a-timestamp"), "unordered")
            self.assertEqual(store.record_confirmed_status(
                **common, status="fulfilled", updated_at=""), "unordered")
            self.assertEqual(store.get("123", "r-1"), {
                "reward_id": "456", "status": "canceled",
                "updated_at": "2026-12-26T13:05:00+01:00",
            })
            self.assertEqual(store.apply_update(
                **common, status="fulfilled", delivery_id="unparseable"), "duplicate")

    def test_timestamp_ordering_normalizes_timezone_offsets_across_write_paths(self):
        with tempfile.TemporaryDirectory() as directory:
            store = TwitchRedemptionStatusStore(Path(directory) / "state.json")
            common = dict(broadcaster_id="123", redemption_id="r-1", reward_id="456")
            self.assertEqual(store.apply_update(
                **common, status="canceled", delivery_id="newer",
                updated_at="2026-12-26T13:05:00+01:00"), "applied")
            self.assertEqual(store.apply_update(
                **common, status="fulfilled", delivery_id="older",
                updated_at="2026-12-26T12:04:00Z"), "stale")
            self.assertEqual(store.reconcile_status(
                **common, status="fulfilled",
                updated_at="2026-12-26T12:04:00+00:00"), "stale")
            self.assertEqual(store.record_confirmed_status(
                **common, status="fulfilled",
                updated_at="2026-12-26T12:04:00Z"), "stale")
            self.assertEqual(store.get("123", "r-1"), {
                "reward_id": "456", "status": "canceled",
                "updated_at": "2026-12-26T13:05:00+01:00",
            })

    def test_lowercase_utc_suffix_preserves_eventsub_timestamp_ordering(self):
        with tempfile.TemporaryDirectory() as directory:
            store = TwitchRedemptionStatusStore(Path(directory) / "state.json")
            common = dict(broadcaster_id="123", redemption_id="r-lower-z",
                          reward_id="456")
            self.assertEqual(store.apply_update(
                **common, status="canceled", delivery_id="lower-z-newer",
                updated_at="2026-12-26T12:05:00z"), "applied")
            self.assertEqual(store.apply_update(
                **common, status="fulfilled", delivery_id="lower-z-older",
                updated_at="2026-12-26T12:04:00Z"), "stale")
            self.assertEqual(store.get("123", "r-lower-z"), {
                "reward_id": "456", "status": "canceled",
                "updated_at": "2026-12-26T12:05:00z",
            })

    def test_same_status_reconciliation_advances_timestamp_watermark(self):
        with tempfile.TemporaryDirectory() as directory:
            store = TwitchRedemptionStatusStore(Path(directory) / "state.json")
            common = dict(broadcaster_id="123", redemption_id="r-1", reward_id="456")
            store.apply_update(**common, status="fulfilled", delivery_id="event-1",
                               updated_at="2026-12-26T12:00:00Z")
            self.assertEqual(store.reconcile_status(**common, status="fulfilled",
                updated_at="2026-12-26T12:05:00Z"), "refreshed")
            self.assertEqual(store.get("123", "r-1")["updated_at"],
                             "2026-12-26T12:05:00Z")
            self.assertEqual(store.reconcile_status(**common, status="fulfilled",
                updated_at="2026-12-26T12:04:00Z"), "unchanged")
            self.assertEqual(store.get("123", "r-1")["updated_at"],
                             "2026-12-26T12:05:00Z")

    def test_same_status_confirmed_helix_refresh_advances_timestamp_watermark(self):
        with tempfile.TemporaryDirectory() as directory:
            store = TwitchRedemptionStatusStore(Path(directory) / "state.json")
            common = dict(broadcaster_id="123", redemption_id="r-1", reward_id="456",
                          status="fulfilled")
            store.record_confirmed_status(**common, updated_at="2026-12-26T12:00:00Z")
            self.assertEqual(store.record_confirmed_status(**common,
                updated_at="2026-12-26T12:05:00Z"), "refreshed")
            self.assertEqual(store.get("123", "r-1")["updated_at"],
                             "2026-12-26T12:05:00Z")

    def test_same_status_reconciliation_repairs_unparseable_timestamp_watermark(self):
        with tempfile.TemporaryDirectory() as directory:
            store = TwitchRedemptionStatusStore(Path(directory) / "state.json")
            common = dict(broadcaster_id="123", redemption_id="r-1", reward_id="456")
            store.apply_update(**common, status="fulfilled", delivery_id="event-1",
                               updated_at="not-a-timestamp")
            self.assertEqual(store.reconcile_status(**common, status="fulfilled",
                updated_at="2026-12-26T12:05:00Z"), "refreshed")
            self.assertEqual(store.record_confirmed_status(**common, status="fulfilled",
                updated_at="2026-12-26T12:06:00Z"), "refreshed")
            self.assertEqual(store.apply_update(**common, status="canceled",
                delivery_id="older", updated_at="2026-12-26T12:04:00Z"), "stale")
            self.assertEqual(store.get("123", "r-1"), {
                "reward_id": "456", "status": "fulfilled",
                "updated_at": "2026-12-26T12:06:00Z",
            })

    def test_confirmed_helix_admin_status_is_persisted_and_rejects_reward_reassignment(self):
        with tempfile.TemporaryDirectory() as directory:
            store = TwitchRedemptionStatusStore(Path(directory) / "state.json")
            args = dict(broadcaster_id="123", redemption_id="r-1", reward_id="456",
                        status="fulfilled", updated_at="2026-12-26T12:00:00+00:00")
            self.assertEqual(store.record_confirmed_status(**args), "recorded")
            self.assertEqual(store.record_confirmed_status(**args), "unchanged")
            self.assertEqual(store.get("123", "r-1"), {
                "reward_id": "456", "status": "fulfilled",
                "updated_at": "2026-12-26T12:00:00+00:00",
            })
            with self.assertRaises(ValueError):
                store.record_confirmed_status(**{**args, "reward_id": "789"})
            with self.assertRaises(ValueError):
                store.record_confirmed_status(**{**args, "status": "unfulfilled"})

    def test_confirmed_helix_recovery_cannot_regress_newer_eventsub_status(self):
        with tempfile.TemporaryDirectory() as directory:
            store = TwitchRedemptionStatusStore(Path(directory) / "state.json")
            store.apply_update(
                broadcaster_id="123", redemption_id="r-1", reward_id="456",
                status="canceled", delivery_id="eventsub-newer",
                updated_at="2026-12-26T12:05:00Z",
            )
            self.assertEqual(store.record_confirmed_status(
                broadcaster_id="123", redemption_id="r-1", reward_id="456",
                status="fulfilled", updated_at="2026-12-26T12:04:00Z",
            ), "stale")
            self.assertEqual(store.get("123", "r-1"), {
                "reward_id": "456", "status": "canceled",
                "updated_at": "2026-12-26T12:05:00Z",
            })
            self.assertEqual(store.snapshot()["revision"], 1)

    def test_numeric_twitch_identities_require_ascii_digits_at_every_write_boundary(self):
        with tempfile.TemporaryDirectory() as directory:
            store = TwitchRedemptionStatusStore(Path(directory) / "state.json")
            valid = {"broadcaster_id": "123", "redemption_id": "r", "reward_id": "456"}
            operations = (
                (store.record_creation, {"status": "unfulfilled", "delivery_id": "d1"}),
                (store.apply_update, {"status": "fulfilled", "delivery_id": "d2"}),
                (store.reconcile_status, {"status": "fulfilled", "updated_at": ""}),
                (store.record_confirmed_status, {"status": "fulfilled", "updated_at": ""}),
            )
            for method, extra in operations:
                for field in ("broadcaster_id", "reward_id"):
                    with self.subTest(method=method.__name__, field=field):
                        with self.assertRaises(ValueError):
                            method(**{**valid, **extra, field: "１２３"})

    def test_update_timestamp_rejects_unpaired_surrogates(self):
        with tempfile.TemporaryDirectory() as directory:
            store = TwitchRedemptionStatusStore(Path(directory) / "state.json")
            with self.assertRaises(ValueError):
                store.apply_update(
                    broadcaster_id="123", redemption_id="r", reward_id="456",
                    status="fulfilled", delivery_id="d", updated_at="bad" + chr(0xD800),
                )

    @unittest.skipUnless(os.name == "posix", "POSIX flock behavior")
    def test_guard_does_not_unlock_when_lock_validation_fails(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as directory:
            store = TwitchRedemptionStatusStore(Path(directory) / "state.json")
            invalid_info = os.stat_result((0, 0, 0, 1, 0, 0, 0, 0, 0, 0))
            with patch("twitch_redemption_status.os.fstat", return_value=invalid_info):
                with patch("fcntl.flock") as flock:
                    with self.assertRaisesRegex(OSError, "Unsafe redemption status lock"):
                        with store._guard():
                            self.fail("unsafe lock must not be yielded")
                    flock.assert_not_called()

    def test_write_closes_temp_descriptor_when_fchmod_fails(self):
        if not hasattr(os, "fchmod"):
            self.skipTest("fchmod is unavailable")
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as directory:
            store = TwitchRedemptionStatusStore(Path(directory) / "state.json")
            with patch("twitch_redemption_status.os.fchmod", side_effect=OSError("chmod failed")):
                with self.assertRaisesRegex(OSError, "chmod failed"):
                    store._write({})
            leftovers = list(Path(directory).glob(".twitch-redemptions-*.tmp"))
            self.assertEqual(leftovers, [])

    def test_write_refuses_to_replace_unsafe_existing_state_target(self):
        if not hasattr(os, "symlink"):
            self.skipTest("symlinks are unavailable")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / "outside.json"
            target.write_text("preserve", encoding="utf-8")
            state_path = root / "state.json"
            state_path.symlink_to(target)
            store = TwitchRedemptionStatusStore(state_path)
            with self.assertRaisesRegex(ValueError, "unsafe"):
                store._write({})
            self.assertEqual(target.read_text(encoding="utf-8"), "preserve")

    def test_duplicate_nested_json_keys_are_rejected_as_invalid_json(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "state.json"
            path.write_text(
                '{"schema_version":6,"revision":0,"redemptions":{},'
                '"deliveries":[],"pending":{},"reconcile_pending":null,'
                '"reconcile_cursors":{},"reconcile_last_reward_id":null,'
                '"overflow_last_reward_id":null,"nested":{"x":1,"x":2}}',
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "invalid JSON"):
                TwitchRedemptionStatusStore(path).snapshot()

    def test_duplicate_json_keys_are_rejected_in_durable_state(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "state.json"
            path.write_text(
                '{"schema_version":6,"schema_version":6,"revision":0,'
                '"redemptions":{},"deliveries":[],"pending":{},'
                '"reconcile_pending":null,"reconcile_cursors":{},'
                '"reconcile_last_reward_id":null,"overflow_last_reward_id":null}',
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "invalid JSON"):
                TwitchRedemptionStatusStore(path).snapshot()

    def test_invalid_utf8_state_is_rejected_as_controlled_validation_error(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "state.json"
            path.write_bytes(b'{"schema_version":6,"invalid":"\\xff"}')
            with self.assertRaisesRegex(ValueError, "invalid UTF-8"):
                TwitchRedemptionStatusStore(path).snapshot()

    def test_deeply_nested_json_is_rejected_as_invalid_state(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "state.json"
            path.write_text("[" * 1500 + "0" + "]" * 1500, encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "invalid JSON"):
                TwitchRedemptionStatusStore(path).snapshot()

    def test_corrupt_nested_state_is_rejected_before_use(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "state.json"
            malformed_states = (
                {"schema_version": 1, "revision": 0, "redemptions": {
                    "１２３:r": {"reward_id": "456", "status": "fulfilled", "updated_at": ""}
                }, "deliveries": []},
                {"schema_version": 1, "revision": 0, "redemptions": {
                    "123:r": {"reward_id": "４５６", "status": "fulfilled", "updated_at": ""}
                }, "deliveries": []},
                {"schema_version": 1, "revision": 0, "redemptions": {
                    "123:r": {"reward_id": "456", "status": "pending", "updated_at": ""}
                }, "deliveries": []},
                {"schema_version": 1, "revision": 0, "redemptions": {}, "deliveries": ["d", "d"]},
                {"schema_version": 1, "revision": 0, "redemptions": {
                    "123:r": {"reward_id": "456", "status": "fulfilled"}
                }, "deliveries": []},
            )
            for state in malformed_states:
                with self.subTest(state=state):
                    path.write_text(__import__("json").dumps(state), encoding="utf-8")
                    with self.assertRaises(ValueError):
                        TwitchRedemptionStatusStore(path).snapshot()

    def test_corrupt_state_rejects_empty_redemption_identity(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "state.json"
            for key in ("123:", ":redemption", "１２３:redemption"):
                state = {"schema_version": 1, "revision": 0, "redemptions": {
                    key: {"reward_id": "456", "status": "fulfilled", "updated_at": ""}
                }, "deliveries": []}
                path.write_text(__import__("json").dumps(state), encoding="utf-8")
                with self.subTest(key=key):
                    with self.assertRaises(ValueError):
                        TwitchRedemptionStatusStore(path).tracked()

    def test_add_state_is_not_accepted_as_an_update(self):
        with tempfile.TemporaryDirectory() as directory:
            store = TwitchRedemptionStatusStore(Path(directory) / "state.json")
            with self.assertRaises(ValueError):
                store.apply_update(broadcaster_id="123", redemption_id="r",
                                   reward_id="456", status="unfulfilled",
                                   delivery_id="d")


    def test_tracked_rejects_malformed_status_filters_without_type_errors(self):
        with tempfile.TemporaryDirectory() as directory:
            store = TwitchRedemptionStatusStore(Path(directory) / "state.json")
            for invalid in ([], {}, 1, True, ""):
                with self.subTest(status=invalid):
                    with self.assertRaises(ValueError):
                        store.tracked(status=invalid)
            self.assertEqual(store.tracked(status="fulfilled"), [])


    def test_state_reader_rejects_symlinked_state_files(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / "outside.json"
            target.write_text(
                '{"schema_version":1,"revision":0,"redemptions":{},"deliveries":[]}',
                encoding="utf-8",
            )
            link = root / "state.json"
            try:
                link.symlink_to(target)
            except (OSError, NotImplementedError):
                self.skipTest("Symbolic links are unavailable on this platform.")
            with self.assertRaisesRegex(ValueError, "state file is unsafe"):
                TwitchRedemptionStatusStore(link).snapshot()

    @unittest.skipUnless(__import__("os").name == "posix", "POSIX permission check")
    def test_state_reader_rejects_group_or_world_accessible_state(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "state.json"
            store = TwitchRedemptionStatusStore(path)
            store.record_creation(
                broadcaster_id="123", redemption_id="r", reward_id="456",
                status="unfulfilled", delivery_id="d",
            )
            path.chmod(0o644)
            with self.assertRaisesRegex(ValueError, "permissions are unsafe"):
                store.snapshot()


if __name__ == "__main__":
    unittest.main()


class TwitchRedemptionIdentityPathParityTests(unittest.TestCase):
    def test_batch_and_confirmed_state_reject_noncanonical_redemption_ids(self):
        with tempfile.TemporaryDirectory() as directory:
            store = TwitchRedemptionStatusStore(Path(directory) / "state.json")
            for redemption_id in ("rédeem", "redemption id", "redemption\\nforged", "x" * 257):
                with self.subTest(redemption_id=redemption_id):
                    with self.assertRaises(ValueError):
                        store.reconcile_status_batch(
                            broadcaster_id="123", reward_id="456",
                            records=[{"redemption_id": redemption_id,
                                      "status": "fulfilled",
                                      "updated_at": "2026-12-26T10:00:00Z"}],
                        )
                    with self.assertRaisesRegex(ValueError, "redemption identity"):
                        store.record_confirmed_status(
                            broadcaster_id="123", redemption_id=redemption_id,
                            reward_id="456", status="fulfilled",
                            updated_at="2026-12-26T10:00:00Z",
                        )
                    with self.assertRaises(ValueError):
                        store.get("123", redemption_id)

    def test_reconciliation_checkpoint_rejects_noncanonical_redemption_ids(self):
        with tempfile.TemporaryDirectory() as directory:
            store = TwitchRedemptionStatusStore(Path(directory) / "state.json")
            for redemption_id in ("rédeem", "redemption id", "x" * 257):
                with self.subTest(redemption_id=redemption_id):
                    with self.assertRaises(ValueError):
                        store.save_reconciliation_checkpoint(
                            reward_id="456", redemption_ids=[redemption_id],
                        )


class TwitchRedemptionReconcileIdentityRegressionTests(unittest.TestCase):
    def test_single_record_reconciliation_rejects_noncanonical_redemption_ids(self):
        with tempfile.TemporaryDirectory() as directory:
            store = TwitchRedemptionStatusStore(Path(directory) / "state.json")
            for redemption_id in ("rédeem", "redemption id", "redemption\\nforged", "x" * 257):
                with self.subTest(redemption_id=redemption_id):
                    with self.assertRaisesRegex(ValueError, "redemption identity"):
                        store.reconcile_status(
                            broadcaster_id="123", redemption_id=redemption_id,
                            reward_id="456", status="fulfilled",
                            updated_at="2026-12-26T10:00:00Z",
                        )


class TwitchRedemptionDeliveryIdentityTests(unittest.TestCase):
    def test_creation_and_update_validation_accept_all_documented_statuses(self):
        statuses = ("unknown", "unfulfilled", "fulfilled", "canceled")
        with tempfile.TemporaryDirectory() as directory:
            store = TwitchRedemptionStatusStore(Path(directory) / "state.json")
            for index, status in enumerate(statuses):
                with self.subTest(status=status):
                    TwitchRedemptionStatusStore.validate_creation(
                        broadcaster_id="123", redemption_id=f"redeem-{index}",
                        reward_id="456", status=status, delivery_id=f"create-{index}",
                    )
                    TwitchRedemptionStatusStore.validate_update(
                        broadcaster_id="123", redemption_id=f"redeem-{index}",
                        reward_id="456", status=status, delivery_id=f"update-{index}",
                    )
                    self.assertEqual(store.record_creation(
                        broadcaster_id="123", redemption_id=f"redeem-{index}",
                        reward_id="456", status=status, delivery_id=f"create-{index}",
                    ), "recorded")
                    self.assertEqual(store.get("123", f"redeem-{index}")["status"], status)

    def test_update_validation_rejects_noncanonical_delivery_ids(self):
        for delivery_id in ("delivery id", "delivery\\nforged", "évent-id", "x" * 257):
            with self.subTest(delivery_id=delivery_id):
                with self.assertRaisesRegex(ValueError, "delivery identity"):
                    TwitchRedemptionStatusStore.validate_update(
                        broadcaster_id="123", redemption_id="redeem-1",
                        reward_id="456", status="fulfilled",
                        delivery_id=delivery_id,
                    )

    def test_delivery_lookup_rejects_noncanonical_values_even_when_not_persisted(self):
        with tempfile.TemporaryDirectory() as directory:
            store = TwitchRedemptionStatusStore(Path(directory) / "state.json")
            for delivery_id in ("", "delivery id", "delivery\\nforged", "évent-id", "x" * 257):
                with self.subTest(delivery_id=delivery_id):
                    with self.assertRaises(ValueError):
                        store.has_delivery(delivery_id)
                    with self.assertRaises(ValueError):
                        store.clear_pending_delivery(delivery_id)

    def test_delivery_ids_require_printable_ascii_tokens(self):
        with tempfile.TemporaryDirectory() as directory:
            store = TwitchRedemptionStatusStore(Path(directory) / "state.json")
            for delivery_id in ("delivery id", "delivery\\nforged", "évent-id", "x" * 257):
                with self.subTest(delivery_id=delivery_id):
                    with self.assertRaisesRegex(ValueError, "delivery identity"):
                        store.validate_creation(
                            broadcaster_id="123", redemption_id="redeem-1",
                            reward_id="456", status="unfulfilled",
                            delivery_id=delivery_id,
                        )
                    with self.assertRaisesRegex(ValueError, "delivery identity"):
                        store.has_delivery(delivery_id)


class TwitchRedemptionPendingCommitTests(unittest.TestCase):
    def test_commit_pending_delivery_atomically_applies_and_acknowledges_creation(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "state.json"
            store = TwitchRedemptionStatusStore(path)
            store.stage_pending_delivery(
                kind="creation", broadcaster_id="123", redemption_id="redeem-1",
                reward_id="456", status="unfulfilled", delivery_id="delivery-1",
                updated_at="2026-12-26T10:00:00Z",
            )
            result = store.commit_pending_delivery("delivery-1")
            self.assertEqual(result, "recorded")
            self.assertEqual(store.get("123", "redeem-1")["status"], "unfulfilled")
            self.assertEqual(store.pending_deliveries(), {})
            self.assertTrue(store.has_delivery("delivery-1"))
            self.assertEqual(store.commit_pending_delivery("delivery-1"), "duplicate")
            self.assertEqual(store.get("123", "redeem-1")["status"], "unfulfilled")

    def test_commit_pending_delivery_respects_event_timestamp_order(self):
        with tempfile.TemporaryDirectory() as directory:
            store = TwitchRedemptionStatusStore(Path(directory) / "state.json")
            store.record_creation(
                broadcaster_id="123", redemption_id="redeem-1", reward_id="456",
                status="unfulfilled", delivery_id="delivery-created",
                created_at="2026-12-26T10:00:00Z",
            )
            store.stage_pending_delivery(
                kind="update", broadcaster_id="123", redemption_id="redeem-1",
                reward_id="456", status="fulfilled", delivery_id="delivery-stale",
                updated_at="2026-12-26T09:00:00Z",
            )
            self.assertEqual(store.commit_pending_delivery("delivery-stale"), "stale")
            self.assertEqual(store.get("123", "redeem-1")["status"], "unfulfilled")
            self.assertEqual(store.pending_deliveries(), {})
            self.assertTrue(store.has_delivery("delivery-stale"))

    def test_commit_pending_delivery_returns_missing_without_mutating_state(self):
        with tempfile.TemporaryDirectory() as directory:
            store = TwitchRedemptionStatusStore(Path(directory) / "state.json")
            self.assertEqual(store.commit_pending_delivery("delivery-missing"), "missing")
            self.assertEqual(store.pending_deliveries(), {})
            self.assertFalse(store.has_delivery("delivery-missing"))



class TwitchRedemptionPendingCommitDurabilityTests(unittest.TestCase):
    def test_committed_pending_delivery_survives_store_restart(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "state.json"
            first = TwitchRedemptionStatusStore(path)
            first.stage_pending_delivery(
                kind="update", broadcaster_id="123", redemption_id="redeem-1",
                reward_id="456", status="fulfilled", delivery_id="delivery-durable",
                updated_at="2026-12-26T11:00:00Z",
            )
            self.assertEqual(first.commit_pending_delivery("delivery-durable"), "applied")
            restarted = TwitchRedemptionStatusStore(path)
            self.assertEqual(restarted.get("123", "redeem-1")["status"], "fulfilled")
            self.assertEqual(restarted.pending_deliveries(), {})
            self.assertTrue(restarted.has_delivery("delivery-durable"))
            self.assertEqual(restarted.commit_pending_delivery("delivery-durable"), "duplicate")

    def test_reward_identity_conflict_keeps_pending_event_for_recovery(self):
        with tempfile.TemporaryDirectory() as directory:
            store = TwitchRedemptionStatusStore(Path(directory) / "state.json")
            store.record_creation(
                broadcaster_id="123", redemption_id="redeem-1", reward_id="456",
                status="unfulfilled", delivery_id="delivery-created",
            )
            store.stage_pending_delivery(
                kind="update", broadcaster_id="123", redemption_id="redeem-1",
                reward_id="789", status="fulfilled", delivery_id="delivery-conflict",
            )
            with self.assertRaisesRegex(ValueError, "reward identity"):
                store.commit_pending_delivery("delivery-conflict")
            self.assertIn("delivery-conflict", store.pending_deliveries())
            self.assertFalse(store.has_delivery("delivery-conflict"))
            self.assertEqual(store.get("123", "redeem-1")["reward_id"], "456")



class TwitchRedemptionCursorRetentionTests(unittest.TestCase):
    def test_new_reward_cursor_evicts_oldest_before_schema_limit_is_exceeded(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "state.json"
            cursors = {str(index): index for index in range(1, 1001)}
            path.write_text(__import__("json").dumps({
                "schema_version": 5,
                "revision": 0,
                "redemptions": {},
                "deliveries": [],
                "pending": {},
                "reconcile_pending": None,
                "reconcile_cursors": cursors,
                "reconcile_last_reward_id": None,
            }), encoding="utf-8")
            store = TwitchRedemptionStatusStore(path)

            store.save_reconciliation_checkpoint(
                reward_id="1001", redemption_ids=["redeem-1001"], next_offset=7,
            )

            self.assertEqual(store.reconciliation_cursor("1001"), 7)
            self.assertEqual(store.reconciliation_cursor("1"), 0)
            self.assertEqual(store.reconciliation_cursor("2"), 2)
            self.assertEqual(len(store._read()["reconcile_cursors"]), 1000)


    def test_active_reward_cursor_is_retained_ahead_of_older_rewards(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "state.json"
            cursors = {str(index): index for index in range(1, 1001)}
            path.write_text(__import__("json").dumps({
                "schema_version": 5,
                "revision": 0,
                "redemptions": {},
                "deliveries": [],
                "pending": {},
                "reconcile_pending": None,
                "reconcile_cursors": cursors,
                "reconcile_last_reward_id": None,
            }), encoding="utf-8")
            store = TwitchRedemptionStatusStore(path)

            store.save_reconciliation_checkpoint(
                reward_id="1", redemption_ids=["redeem-1"], next_offset=11,
            )
            store.save_reconciliation_checkpoint(
                reward_id="1001", redemption_ids=["redeem-1001"], next_offset=7,
            )

            self.assertEqual(store.reconciliation_cursor("1"), 11)
            self.assertEqual(store.reconciliation_cursor("2"), 0)
            self.assertEqual(store.reconciliation_cursor("1001"), 7)


    def test_replayed_checkpoint_refreshes_lru_even_when_offset_is_unchanged(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "state.json"
            cursors = {str(index): index for index in range(1, 1001)}
            path.write_text(__import__("json").dumps({
                "schema_version": 5,
                "revision": 0,
                "redemptions": {},
                "deliveries": [],
                "pending": {},
                "reconcile_pending": None,
                "reconcile_cursors": cursors,
                "reconcile_last_reward_id": None,
            }), encoding="utf-8")
            store = TwitchRedemptionStatusStore(path)

            # Reward 1's offset is unchanged, but processing its checkpoint
            # proves it is active and should protect it from the next eviction.
            store.save_reconciliation_checkpoint(
                reward_id="1", redemption_ids=["redeem-1"], next_offset=1,
            )
            store.save_reconciliation_checkpoint(
                reward_id="1001", redemption_ids=["redeem-1001"], next_offset=7,
            )

            self.assertEqual(store.reconciliation_cursor("1"), 1)
            self.assertEqual(store.reconciliation_cursor("2"), 0)
            self.assertEqual(store.reconciliation_cursor("1001"), 7)



class TwitchRedemptionPendingRecoveryTests(unittest.TestCase):
    def test_recovery_replays_independent_records_and_keeps_conflicts_pending(self):
        with tempfile.TemporaryDirectory() as directory:
            store = TwitchRedemptionStatusStore(Path(directory) / "state.json")
            store.record_creation(
                broadcaster_id="123", redemption_id="redeem-conflict",
                reward_id="456", status="unfulfilled",
                delivery_id="delivery-existing",
            )
            store.stage_pending_delivery(
                kind="update", broadcaster_id="123",
                redemption_id="redeem-conflict", reward_id="789",
                status="fulfilled", delivery_id="delivery-conflict",
            )
            store.stage_pending_delivery(
                kind="creation", broadcaster_id="123",
                redemption_id="redeem-recovered", reward_id="456",
                status="unfulfilled", delivery_id="delivery-recovered",
            )

            result = store.recover_pending_deliveries()

            self.assertEqual(result["processed"], 2)
            self.assertEqual(result["remaining"], 1)
            self.assertEqual(result["failed"], 1)
            self.assertEqual(result["failure_types"], {"ValueError": 1})
            self.assertEqual(result["results"], ["error", "recorded"])
            self.assertNotIn("delivery-conflict", str(result))
            self.assertNotIn("delivery-recovered", str(result))
            self.assertIn("delivery-conflict", store.pending_deliveries())
            self.assertTrue(store.has_delivery("delivery-recovered"))
            self.assertEqual(store.get("123", "redeem-recovered")["status"], "unfulfilled")

    def test_failed_first_record_rotates_so_later_work_is_not_starved(self):
        with tempfile.TemporaryDirectory() as directory:
            store = TwitchRedemptionStatusStore(Path(directory) / "state.json")
            store.record_creation(
                broadcaster_id="123", redemption_id="redeem-conflict",
                reward_id="456", status="unfulfilled", delivery_id="delivery-existing",
            )
            store.stage_pending_delivery(
                kind="update", broadcaster_id="123", redemption_id="redeem-conflict",
                reward_id="789", status="fulfilled", delivery_id="delivery-conflict",
            )
            store.stage_pending_delivery(
                kind="creation", broadcaster_id="123", redemption_id="redeem-later",
                reward_id="456", status="unfulfilled", delivery_id="delivery-later",
            )
            first = store.recover_pending_deliveries(limit=1)
            self.assertEqual(first["results"], ["error"])
            self.assertEqual(list(store.pending_deliveries()), ["delivery-later", "delivery-conflict"])
            second = store.recover_pending_deliveries(limit=1)
            self.assertEqual(second["results"], ["recorded"])
            self.assertTrue(store.has_delivery("delivery-later"))
            self.assertIn("delivery-conflict", store.pending_deliveries())

    def test_recovery_batch_limit_leaves_later_records_for_next_pass(self):
        with tempfile.TemporaryDirectory() as directory:
            store = TwitchRedemptionStatusStore(Path(directory) / "state.json")
            for index in range(3):
                store.stage_pending_delivery(
                    kind="creation", broadcaster_id="123",
                    redemption_id=f"redeem-{index}", reward_id="456",
                    status="unfulfilled", delivery_id=f"delivery-{index}",
                )

            first = store.recover_pending_deliveries(limit=2)
            second = store.recover_pending_deliveries(limit=2)

            self.assertEqual(first["processed"], 2)
            self.assertEqual(first["remaining"], 1)
            self.assertEqual(second["processed"], 1)
            self.assertEqual(second["remaining"], 0)

    def test_recovery_rejects_unbounded_or_boolean_limits(self):
        with tempfile.TemporaryDirectory() as directory:
            store = TwitchRedemptionStatusStore(Path(directory) / "state.json")
            for limit in (True, 0, -1, 1025, 1.5):
                with self.subTest(limit=limit):
                    with self.assertRaises(ValueError):
                        store.recover_pending_deliveries(limit=limit)


class TwitchRedemptionRecoveryDiagnosticsTests(unittest.TestCase):
    def test_recovery_reports_failure_categories_without_exposing_delivery_ids(self):
        with tempfile.TemporaryDirectory() as directory:
            store = TwitchRedemptionStatusStore(Path(directory) / "state.json")
            store.stage_pending_delivery(
                kind="update", broadcaster_id="123", redemption_id="conflict",
                reward_id="456", status="fulfilled", delivery_id="delivery-private",
            )
            store.record_creation(
                broadcaster_id="123", redemption_id="conflict", reward_id="789",
                status="unfulfilled", delivery_id="prior-delivery",
            )
            result = store.recover_pending_deliveries()
            self.assertEqual(result["failed"], 1)
            self.assertEqual(result["failure_types"], {"ValueError": 1})
            self.assertEqual(result["remaining"], 1)
            self.assertNotIn("delivery-private", str(result))

    def test_late_creation_delivery_cannot_regress_earlier_committed_update(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "redemptions.json"
            store = TwitchRedemptionStatusStore(path)
            common = {
                "broadcaster_id": "123", "redemption_id": "creation-race",
                "reward_id": "456",
            }
            # EventSub update can be committed before its creation delivery is
            # observed/recovered. The late creation is acknowledged, not applied.
            self.assertEqual(store.apply_update(
                **common, status="fulfilled", delivery_id="update-first",
                updated_at="2026-12-26T12:05:00Z",
            ), "applied")
            store.stage_pending_delivery(
                kind="creation", **common, status="unfulfilled",
                delivery_id="creation-late",
                updated_at="2026-12-26T12:00:00Z",
            )
            restarted = TwitchRedemptionStatusStore(path)
            self.assertEqual(
                restarted.commit_pending_delivery("creation-late"), "recorded"
            )
            self.assertEqual(restarted.get("123", "creation-race"), {
                "reward_id": "456", "status": "fulfilled",
                "updated_at": "2026-12-26T12:05:00Z",
            })
            self.assertTrue(restarted.has_delivery("creation-late"))
            self.assertEqual(restarted.pending_deliveries(), {})

    def test_uuid_reward_ids_are_supported_in_persisted_status_and_reconciliation(self):
        reward_id = "7f8a1b2c-3d4e-4f50-8a9b-0c1d2e3f4a5b"
        with tempfile.TemporaryDirectory() as root:
            store = TwitchRedemptionStatusStore(Path(root) / "redemptions.json")
            self.assertEqual(store.record_creation(
                broadcaster_id="123", redemption_id="redemption-uuid",
                reward_id=reward_id, status="unfulfilled",
                delivery_id="uuid-create", created_at="2026-12-29T10:00:00Z",
            ), "recorded")
            self.assertEqual(store.get("123", "redemption-uuid")["reward_id"], reward_id)
            store.save_reconciliation_checkpoint(
                reward_id=reward_id, redemption_ids=["redemption-uuid"], next_offset=1,
            )
            self.assertEqual(store.reconciliation_cursor(reward_id), 1)
            self.assertEqual(store.apply_update(
                broadcaster_id="123", redemption_id="redemption-uuid",
                reward_id=reward_id, status="fulfilled",
                delivery_id="uuid-update", updated_at="2026-12-29T10:01:00Z",
            ), "applied")
            self.assertEqual(store.get("123", "redemption-uuid")["status"], "fulfilled")

