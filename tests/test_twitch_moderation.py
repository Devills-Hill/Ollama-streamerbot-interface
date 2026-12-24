import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from twitch_credentials import save_twitch_credentials
from twitch_moderation import TwitchModerationClient, MODERATION_SCOPE
from provider_contracts import DeliveryResult


class FakeResponse:
    def __init__(self, status_code, payload=None):
        self.status_code = status_code
        self.payload = payload

    def json(self):
        return self.payload


class TwitchModerationClientTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        save_twitch_credentials(self.root, {"client_id": "client-id", "client_secret": "secret"})
        self.oauth = Mock()
        self.oauth.store.status.return_value = {
            "connected": True, "user_id": "moderator-1", "scopes": [MODERATION_SCOPE]
        }
        self.oauth.get_valid_access_token.return_value = "access-token"
        self.session = Mock()

    def make_client(self):
        return TwitchModerationClient(self.root, "broadcaster-1", self.oauth, session=self.session)

    def test_timeout_requires_matching_success_acknowledgement(self):
        self.session.post.return_value = FakeResponse(200, {"data": [{
            "broadcaster_id": "broadcaster-1", "moderator_id": "moderator-1", "user_id": "target-1"
        }]})
        result = self.make_client().timeout_user("target-1", 300, "rule")
        self.assertEqual(result.status, "sent")
        kwargs = self.session.post.call_args.kwargs
        self.assertEqual(kwargs["json"]["data"], {"user_id": "target-1", "duration": 300, "reason": "rule"})
        self.assertIn("moderator_id=moderator-1", self.session.post.call_args.args[0])

    def test_missing_scope_and_invalid_duration_fail_closed(self):
        self.oauth.store.status.return_value["scopes"] = []
        self.assertEqual(self.make_client().timeout_user("target-1", 60).status, "permanent_failure")
        self.assertEqual(self.make_client().timeout_user("target-1", 0).status, "rejected")
        self.session.post.assert_not_called()

    def test_unverified_acknowledgement_is_unknown(self):
        self.session.post.return_value = FakeResponse(200, {"data": [{
            "broadcaster_id": "other", "moderator_id": "moderator-1", "user_id": "target-1"
        }]})
        self.assertEqual(self.make_client().timeout_user("target-1", 60).status, "unknown")

    def test_timeout_network_ambiguity_is_not_reported_as_success(self):
        import requests
        self.session.post.side_effect = requests.Timeout()
        self.assertEqual(self.make_client().timeout_user("target-1", 60).status, "unknown")

    def test_oversized_timeout_acknowledgement_is_unknown_without_json_parsing(self):
        response = FakeResponse(200, {"data": [{
            "broadcaster_id": "broadcaster-1", "moderator_id": "moderator-1", "user_id": "target-1"
        }]})
        response.content = b"x" * (16 * 1024 + 1)
        response.json = Mock(side_effect=AssertionError("oversized body must not be parsed"))
        self.session.post.return_value = response
        self.assertEqual(self.make_client().timeout_user("target-1", 60).status, "unknown")


if __name__ == "__main__":
    unittest.main()


class TwitchPermanentBanTransportTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        save_twitch_credentials(self.root, {"client_id": "client-id", "client_secret": "secret"})
        self.oauth = Mock()
        self.oauth.store.status.return_value = {
            "connected": True, "user_id": "moderator-1", "scopes": [MODERATION_SCOPE]
        }
        self.oauth.get_valid_access_token.return_value = "access-token"
        self.session = Mock()
        self.client = TwitchModerationClient(self.root, "broadcaster-1", self.oauth, session=self.session)

    def test_permanent_ban_verifies_full_response_identity(self):
        self.session.post.return_value = FakeResponse(200, {"data": [{
            "broadcaster_id": "broadcaster-1", "moderator_id": "moderator-1", "user_id": "target-1"
        }]})
        result = self.client.ban_user("target-1", "Repeated harassment")
        self.assertEqual(result.status, "sent")
        self.assertEqual(self.session.post.call_args.kwargs["json"],
                         {"data": {"user_id": "target-1", "reason": "Repeated harassment"}})
        self.assertIn("moderator_id=moderator-1", self.session.post.call_args.args[0])

    def test_unban_requires_no_content_success(self):
        self.session.delete.return_value = FakeResponse(204)
        result = self.client.unban_user("target-1")
        self.assertEqual(result.status, "sent")
        self.assertIn("user_id=target-1", self.session.delete.call_args.args[0])
        self.assertIn("moderator_id=moderator-1", self.session.delete.call_args.args[0])

    def test_unban_unexpected_success_body_is_not_accepted(self):
        self.session.delete.return_value = FakeResponse(200, {"data": []})
        self.assertEqual(self.client.unban_user("target-1").status, "permanent_failure")

    def test_permanent_ban_timeout_is_ambiguous(self):
        import requests
        self.session.post.side_effect = requests.Timeout()
        self.assertEqual(self.client.ban_user("target-1").status, "unknown")

    def test_oversized_ban_acknowledgement_is_unknown_without_json_parsing(self):
        response = FakeResponse(200, {"data": [{
            "broadcaster_id": "broadcaster-1", "moderator_id": "moderator-1", "user_id": "target-1"
        }]})
        response.content = b"x" * (16 * 1024 + 1)
        response.json = Mock(side_effect=AssertionError("oversized body must not be parsed"))
        self.session.post.return_value = response
        self.assertEqual(self.client.ban_user("target-1").status, "unknown")
