"""Regression coverage for Twitch reward-redemption actor identity propagation."""
import unittest

from provider_contracts import NormalizedEvent, ViewerIdentity
from twitch_provider_adapter import normalized_twitch_event_to_runtime


class TwitchRewardRedemptionIdentityTests(unittest.TestCase):
    def _event(self, *, actor_id="viewer-1", user_id="viewer-1", account_id="channel-1"):
        return NormalizedEvent(
            provider="twitch",
            platform="twitch",
            event_type="channel.reward_redemption",
            channel_id="channel-1",
            account_id=account_id,
            actor_id=actor_id,
            occurred_at="2026-12-25T12:00:00Z",
            delivery_id="redemption-delivery-1",
            data={
                "broadcaster_user_id": "channel-1",
                "user_id": user_id,
                "user_login": "viewer",
                "user_name": "Viewer",
                "reward": {"id": "reward-1", "title": "Test", "cost": 10},
                "user_input": "",
            },
        )

    def test_verified_actor_identity_is_carried_to_runtime_user(self):
        event = self._event()
        mapped = normalized_twitch_event_to_runtime(event)
        identity = mapped["data"]["user"]["identity"]
        self.assertEqual(identity["provider"], "twitch")
        self.assertEqual(identity["platform"], "twitch")
        self.assertEqual(identity["accountId"], "channel-1")
        self.assertEqual(identity["userId"], "viewer-1")
        self.assertEqual(identity["key"], event.actor_identity.key)

    def test_actor_payload_mismatch_does_not_fabricate_runtime_identity(self):
        mapped = normalized_twitch_event_to_runtime(
            self._event(actor_id="different-viewer", user_id="viewer-1")
        )
        self.assertNotIn("identity", mapped["data"]["user"])

    def test_missing_account_does_not_fabricate_runtime_identity(self):
        mapped = normalized_twitch_event_to_runtime(
            self._event(account_id=None)
        )
        self.assertNotIn("identity", mapped["data"]["user"])


if __name__ == "__main__":
    unittest.main()
