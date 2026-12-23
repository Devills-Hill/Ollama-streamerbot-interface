from __future__ import annotations

import unittest

from twitch_helix import (
    TwitchHelixClient, TwitchHelixAuthenticationError, TwitchHelixRateLimitError,
    TwitchHelixTransientError, TwitchHelixRequestError, USERS_URL,
)


class FakeTokenProvider:
    def __init__(self, token="app-token"):
        self.token = token
        self.invalidated = 0

    def get_access_token(self):
        return self.token

    def invalidate(self):
        self.invalidated += 1


class FakeResponse:
    def __init__(self, status=200, payload=None, content=None):
        self.status_code = status
        self.payload = payload if payload is not None else {"data": []}
        self.content = content if content is not None else b"{}"

    def json(self):
        return self.payload


class FakeSession:
    def __init__(self, response):
        self.response = response
        self.calls = []

    def get(self, url, **kwargs):
        self.calls.append((url, kwargs))
        return self.response


class TwitchHelixTests(unittest.TestCase):
    def setUp(self):
        self.tokens = FakeTokenProvider()
        self.response = FakeResponse(payload={"data": [{
            "id": "123", "login": "someuser", "display_name": "SomeUser",
            "email": "must-not-be-retained@example.invalid",
        }]})
        self.session = FakeSession(self.response)
        self.client = TwitchHelixClient("client-id", self.tokens, session=self.session)

    def test_lookup_maps_identity_and_uses_required_headers(self):
        user = self.client.resolve_viewer("SomeUser")
        self.assertEqual((user.user_id, user.login, user.display_name), ("123", "someuser", "SomeUser"))
        self.assertEqual(user.provider, "twitch-helix")
        url, call = self.session.calls[0]
        self.assertEqual(url, USERS_URL)
        self.assertEqual(call["headers"], {
            "Authorization": "Bearer app-token", "Client-Id": "client-id"
        })
        self.assertEqual(call["params"], [("login", "SomeUser")])
        self.assertNotIn("email", user.__dict__)

    def test_batch_ids_and_logins_are_encoded_as_repeated_params(self):
        self.client.get_users(logins=["alpha", "beta"], user_ids=["1"])
        self.assertEqual(self.session.calls[0][1]["params"], [
            ("login", "alpha"), ("login", "beta"), ("id", "1")
        ])

    def test_empty_data_is_not_found(self):
        self.session.response = FakeResponse(payload={"data": []})
        self.assertIsNone(self.client.resolve_viewer("missing"))

    def test_validates_lookup_count_and_empty_input(self):
        with self.assertRaises(ValueError):
            self.client.get_users()
        with self.assertRaises(ValueError):
            self.client.get_users(logins=[str(i) for i in range(101)])

    def test_auth_failure_invalidates_token(self):
        self.session.response = FakeResponse(status=401)
        with self.assertRaises(TwitchHelixAuthenticationError):
            self.client.resolve_viewer("viewer")
        self.assertEqual(self.tokens.invalidated, 1)

    def test_rate_limit_and_server_errors_are_distinguished(self):
        self.session.response = FakeResponse(status=429)
        with self.assertRaises(TwitchHelixRateLimitError):
            self.client.resolve_viewer("viewer")
        self.session.response = FakeResponse(status=503)
        with self.assertRaises(TwitchHelixTransientError):
            self.client.resolve_viewer("viewer")

    def test_other_client_errors_are_rejected_without_body_leak(self):
        self.session.response = FakeResponse(status=403, payload={"message": "secret material"})
        with self.assertRaises(TwitchHelixRequestError) as caught:
            self.client.resolve_viewer("viewer")
        self.assertNotIn("secret material", str(caught.exception))

    def test_malformed_and_oversized_responses_fail_closed(self):
        self.session.response = FakeResponse(payload={"wrong": []})
        with self.assertRaises(TwitchHelixRequestError):
            self.client.resolve_viewer("viewer")
        self.session.response = FakeResponse(content=b"x" * 1_048_577)
        with self.assertRaises(TwitchHelixRequestError):
            self.client.resolve_viewer("viewer")
        self.session.response = FakeResponse(payload={"data": [{"id": "1"}]})
        with self.assertRaises(TwitchHelixRequestError):
            self.client.resolve_viewer("viewer")

    def test_requires_client_id(self):
        with self.assertRaises(ValueError):
            TwitchHelixClient("", self.tokens, session=self.session)


if __name__ == "__main__":
    unittest.main()
