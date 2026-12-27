"""Regression coverage for native points-store validation boundaries."""
import unittest

from action_points import PointsStore


class PointsStoreValidationTests(unittest.TestCase):
    def test_award_applies_user_and_all_matching_group_multipliers_atomically(self):
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as directory:
            store = PointsStore(Path(directory) / "points.json")
            store.define("points", "Points", "Points", 10)
            store.set_user_multiplier("points", "twitch", "viewer-1", 1.5)
            store.set_group_members("twitch", "subscriber", ["viewer-1", "viewer-2"])
            store.set_group_members("twitch", "vip", ["viewer-1"])
            store.set_group_multiplier("points", "subscriber", 2)
            store.set_group_multiplier("points", "vip", 0.5)

            balance = store.award_with_multipliers(
                "points", "twitch", "viewer-1", 10, operation_id="award-1",
            )

            # 10 * 1.5 * 2 * 0.5 = 15; opening balance is 10.
            self.assertEqual(balance, 25)
            self.assertEqual(store.get_balance("points", "twitch", "viewer-1"), 25)
            self.assertEqual(store.award_with_multipliers(
                "points", "twitch", "viewer-1", 10, operation_id="award-1",
            ), 25)

    def test_award_without_matching_group_uses_user_multiplier_only(self):
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as directory:
            store = PointsStore(Path(directory) / "points.json")
            store.define("points", "Points", "Points", 0)
            store.set_user_multiplier("points", "twitch", "viewer-1", 1.25)
            store.set_group_members("youtube", "vip", ["viewer-1"])
            store.set_group_multiplier("points", "vip", 10)

            self.assertEqual(
                store.award_with_multipliers("points", "twitch", "viewer-1", 8),
                10,
            )

    def test_bulk_award_applies_each_recipient_multiplier_atomically(self):
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as directory:
            store = PointsStore(Path(directory) / "points.json")
            store.define("points", "Points", "Points", 0)
            store.set_user_multiplier("points", "twitch", "viewer-1", 2)
            store.set_user_multiplier("points", "twitch", "viewer-2", 0.5)
            store.set_group_members("twitch", "vip", ["viewer-1"])
            store.set_group_multiplier("points", "vip", 3)

            self.assertEqual(store.award_many(
                "points", [("twitch", "viewer-1"), ("twitch", "viewer-2")], 10,
                operation_id="community-reward",
            ), 2)
            self.assertEqual(store.get_balance("points", "twitch", "viewer-1"), 60)
            self.assertEqual(store.get_balance("points", "twitch", "viewer-2"), 5)

    def test_native_membership_group_names_override_legacy_points_membership(self):
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as directory:
            store = PointsStore(Path(directory) / "points.json")
            store.define("points", "Points", "Points", 0)
            store.set_group_members("twitch", "legacy", ["viewer-1"])
            store.set_group_multiplier("points", "legacy", 100)
            store.set_group_multiplier("points", "vip", 3)

            self.assertEqual(
                store.award_with_multipliers(
                    "points", "twitch", "viewer-1", 10, group_names=["vip"],
                ),
                30,
            )

    def test_bulk_award_accepts_application_membership_group_names(self):
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as directory:
            store = PointsStore(Path(directory) / "points.json")
            store.define("points", "Points", "Points", 0)
            store.set_group_multiplier("points", "vip", 4)

            self.assertEqual(store.award_many(
                "points", [("twitch", "viewer-1"), ("twitch", "viewer-2")], 5,
                group_names_by_member={
                    ("twitch", "viewer-1"): ["vip"],
                    ("twitch", "viewer-2"): [],
                },
            ), 2)
            self.assertEqual(store.get_balance("points", "twitch", "viewer-1"), 20)
            self.assertEqual(store.get_balance("points", "twitch", "viewer-2"), 5)

    def test_unhashable_membership_record_is_rejected_as_invalid_store(self):
        document = PointsStore._empty()
        document["definitions"]["points"] = {
            "name": "Points",
            "currency": "Points",
            "starting_balance": 0,
        }
        document["memberships"]["group"] = [{"user_id": "viewer-1"}]

        with self.assertRaisesRegex(ValueError, "Group member"):
            PointsStore._validate(document)


    def test_spend_operation_id_is_idempotent_and_returns_original_result(self):
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as directory:
            store = PointsStore(Path(directory) / "points.json")
            store.define("points", "Points", "Points", 100)
            self.assertEqual(store.spend(
                "points", "twitch", "viewer-1", 25,
                operation_id="redeem:123", reason="channel point redemption",
            ), 75)
            self.assertEqual(store.award("points", "twitch", "viewer-1", 10), 85)
            # A replay reports the original debit result and does not debit twice.
            self.assertEqual(store.spend(
                "points", "twitch", "viewer-1", 25,
                operation_id="redeem:123", reason="channel point redemption",
            ), 75)
            self.assertEqual(store.get_balance("points", "twitch", "viewer-1"), 85)

    def test_spend_operation_id_cannot_be_reused_for_another_transaction(self):
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as directory:
            store = PointsStore(Path(directory) / "points.json")
            store.define("points", "Points", "Points", 100)
            store.spend(
                "points", "twitch", "viewer-1", 25,
                operation_id="redeem:123", reason="channel point redemption",
            )
            for args in (
                ("viewer-2", 25, "channel point redemption"),
                ("viewer-1", 30, "channel point redemption"),
                ("viewer-1", 25, "manual adjustment"),
            ):
                with self.subTest(args=args):
                    with self.assertRaisesRegex(ValueError, "different points mutation"):
                        store.spend(
                            "points", "twitch", args[0], args[1],
                            operation_id="redeem:123", reason=args[2],
                        )
            self.assertEqual(store.get_balance("points", "twitch", "viewer-1"), 75)
            self.assertEqual(store.get_balance("points", "twitch", "viewer-2"), 100)


    def test_transfer_operation_id_is_bound_to_both_users_and_amount(self):
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as directory:
            store = PointsStore(Path(directory) / "points.json")
            store.define("points", "Points", "Points", 100)
            self.assertEqual(store.transfer(
                "points", "twitch", "sender", "twitch", "recipient", 20,
                operation_id="transfer:123",
            ), (80, 120))
            self.assertEqual(store.transfer(
                "points", "twitch", "sender", "twitch", "recipient", 20,
                operation_id="transfer:123",
            ), (80, 120))
            with self.assertRaisesRegex(ValueError, "different points transfer"):
                store.transfer(
                    "points", "twitch", "sender", "twitch", "other", 20,
                    operation_id="transfer:123",
                )
            with self.assertRaisesRegex(ValueError, "different points transfer"):
                store.transfer(
                    "points", "twitch", "sender", "twitch", "recipient", 30,
                    operation_id="transfer:123",
                )
            self.assertEqual(store.get_balance("points", "twitch", "sender"), 80)
            self.assertEqual(store.get_balance("points", "twitch", "recipient"), 120)


if __name__ == "__main__":
    unittest.main()
