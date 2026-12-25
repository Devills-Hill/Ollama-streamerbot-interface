"""Regression coverage for native points-store validation boundaries."""
import unittest

from action_points import PointsStore


class PointsStoreValidationTests(unittest.TestCase):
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


if __name__ == "__main__":
    unittest.main()
