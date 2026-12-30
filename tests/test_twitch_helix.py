from __future__ import annotations

import unittest
from unittest.mock import patch

import requests

from twitch_helix import (
    TwitchHelixClient, TwitchHelixAuthenticationError, TwitchHelixRateLimitError,
    TwitchHelixTransientError, TwitchHelixRequestError, TwitchHelixAuthorizationError,
    TwitchHelixMutationUnknownError, USERS_URL,
)
from twitch_app_token import TwitchTokenTransientError


class FakeTokenProvider:
    def __init__(self, token="app-token"):
        self.token = token
        self.invalidated = 0
        self.rejected_tokens = []

    def get_access_token(self):
        return self.token

    def invalidate(self, rejected_token=None):
        self.invalidated += 1
        self.rejected_tokens.append(rejected_token)


class FakeResponse:
    def __init__(self, status=200, payload=None, content=None, chunks=None):
        self.status_code = status
        self.payload = payload if payload is not None else {"data": []}
        self.content = content
        self.chunks = chunks
        self.closed = False

    def iter_content(self, chunk_size=4096):
        if self.chunks is not None:
            yield from self.chunks
        elif self.content is not None:
            yield self.content
        else:
            import json
            yield json.dumps(self.payload).encode("utf-8")

    def close(self):
        self.closed = True


class FakeSession:
    def __init__(self, response):
        self.response = response
        self.calls = []

    def get(self, url, **kwargs):
        self.calls.append((url, kwargs))
        return self.response

    def post(self, url, **kwargs):
        self.calls.append(("POST", url, kwargs))
        return self.response

    def patch(self, url, **kwargs):
        self.calls.append(("PATCH", url, kwargs))
        return self.response

    def delete(self, url, **kwargs):
        self.calls.append(("DELETE", url, kwargs))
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

    def _charity_campaign(self, **overrides):
        campaign = {
            "id": "campaign-1", "broadcaster_id": "123",
            "broadcaster_login": "streamer", "broadcaster_name": "Streamer",
            "charity_name": "Example Charity", "charity_description": "A good cause",
            "charity_logo": "https://cdn.example/logo.png",
            "charity_website": "https://charity.example/",
            "current_amount": {"value": 12345, "decimal_places": 2, "currency": "EUR"},
            "target_amount": {"value": 50000, "decimal_places": 2, "currency": "EUR"},
        }
        campaign.update(overrides)
        return campaign

    def test_get_charity_campaign_preserves_minor_units_and_currency(self):
        self.session.response = FakeResponse(payload={"data": [self._charity_campaign()]})
        campaign = self.client.get_charity_campaign("123", "broadcaster-token")
        self.assertEqual(campaign["current_amount"], {
            "value": 12345, "decimal_places": 2, "currency": "EUR",
        })
        self.assertEqual(campaign["target_amount"]["value"], 50000)
        url, kwargs = self.session.calls[-1]
        self.assertEqual(url, "https://api.twitch.tv/helix/charity/campaigns")
        self.assertEqual(kwargs["params"], [("broadcaster_id", "123")])
        self.assertEqual(kwargs["headers"]["Authorization"], "Bearer broadcaster-token")
        self.assertTrue(self.session.response.closed)

    def test_get_charity_campaign_returns_none_when_no_campaign_is_active(self):
        self.session.response = FakeResponse(payload={"data": []})
        self.assertIsNone(self.client.get_charity_campaign("123", "broadcaster-token"))

    def test_get_charity_campaign_rejects_invalid_campaign_fields(self):
        invalid = (
            {"broadcaster_id": "999"},
            {"current_amount": {"value": True, "decimal_places": 2, "currency": "EUR"}},
            {"target_amount": {"value": -1, "decimal_places": 2, "currency": "EUR"}},
            {"current_amount": {"value": 100, "decimal_places": 2, "currency": "eur"}},
            {"charity_logo": "http://cdn.example/logo.png"},
            {"charity_website": "https://user:pass@charity.example/"},
            {"charity_name": "bad\\x01name"},
        )
        for changes in invalid:
            campaign = self._charity_campaign(**changes)
            self.session.response = FakeResponse(payload={"data": [campaign]})
            with self.subTest(changes=changes), self.assertRaises(TwitchHelixRequestError):
                self.client.get_charity_campaign("123", "broadcaster-token")

    def test_get_charity_campaign_maps_provider_authorization_and_rate_limits(self):
        for status, error in (
            (401, TwitchHelixAuthenticationError),
            (403, TwitchHelixAuthorizationError),
            (429, TwitchHelixRateLimitError),
            (503, TwitchHelixTransientError),
        ):
            self.session.response = FakeResponse(status=status)
            with self.subTest(status=status), self.assertRaises(error):
                self.client.get_charity_campaign("123", "broadcaster-token")
            self.assertTrue(self.session.response.closed)

    def test_get_charity_campaign_treats_timeout_statuses_as_transient(self):
        for status in (408, 425):
            with self.subTest(status=status):
                self.session.response = FakeResponse(status=status)
                with self.assertRaises(TwitchHelixTransientError):
                    self.client.get_charity_campaign("123", "broadcaster-token")
                self.assertTrue(self.session.response.closed)

    def test_get_charity_campaign_validates_identity_and_token_before_request(self):
        before = len(self.session.calls)
        for broadcaster_id, token in (("bad-id", "token"), ("123", ""), ("123", "bad\\ntoken")):
            with self.subTest(broadcaster_id=broadcaster_id), self.assertRaises(ValueError):
                self.client.get_charity_campaign(broadcaster_id, token)
        self.assertEqual(len(self.session.calls), before)

    def test_user_lookup_rejects_invalid_login_and_id_before_token_access(self):
        for kwargs in (
            {"logins": ["bad login"]}, {"logins": ["x" * 26]},
            {"logins": ["bad\\nlogin"]}, {"user_ids": ["not-numeric"]},
            {"user_ids": ["١٢٣"]}, {"user_ids": ["1" * 33]},
            {"user_ids": [123]},
        ):
            with self.subTest(kwargs=kwargs):
                with self.assertRaises(ValueError):
                    self.client.get_users(**kwargs)
                with self.assertRaises(ValueError):
                    self.client.get_user_profiles(**kwargs)
        self.assertEqual(self.session.calls, [])
        self.assertEqual(self.tokens.invalidated, 0)

    def test_create_prediction_posts_valid_payload_and_checks_acknowledgement(self):
        outcomes = [{"id": "outcome-1", "title": "Yes", "users": 0, "channel_points": 0},
                    {"id": "outcome-2", "title": "No", "users": 0, "channel_points": 0}]
        self.session.response = FakeResponse(payload={"data": [{
            "id": "prediction-1", "broadcaster_id": "123", "title": "Will it happen?",
            "status": "ACTIVE", "outcomes": outcomes,
        }]})
        result = self.client.create_prediction("123", "Will it happen?", ["Yes", "No"], 300, "broadcaster-token")
        method, url, call = self.session.calls[0]
        self.assertEqual((method, url), ("POST", "https://api.twitch.tv/helix/predictions"))
        self.assertEqual(call["json"], {"broadcaster_id": "123", "title": "Will it happen?",
            "outcomes": [{"title": "Yes"}, {"title": "No"}], "prediction_window": 300})
        self.assertEqual(call["headers"]["Authorization"], "Bearer broadcaster-token")
        self.assertEqual(result["prediction_id"], "prediction-1")
        self.assertTrue(self.session.response.closed)

    def test_create_prediction_rejects_invalid_values_before_request(self):
        cases = [
            ("123", "question", ["same", "SAME"], 300),
            ("bad", "question", ["yes", "no"], 300),
            ("123", "x" * 46, ["yes", "no"], 300),
            ("123", "question\\ninvalid", ["yes", "no"], 300),
            ("123", "question\\ud800", ["yes", "no"], 300),
            ("123", "question", ["yes\\ninvalid", "no"], 300),
            ("123", "question", ["yes\\ud800", "no"], 300),
            ("123", "question", ["yes"], 300),
            ("123", "question", ["yes", "no"], True),
            ("123", "question", ["yes", "no"], 29),
        ]
        for args in cases:
            with self.subTest(args=args), self.assertRaises(ValueError):
                self.client.create_prediction(*args, "broadcaster-token")
        self.assertEqual(self.session.calls, [])

    def test_create_prediction_rejects_malformed_acknowledgement_identity(self):
        for prediction_id in ("", "bad/id", "bad\\nidentity", "x" * 129):
            with self.subTest(prediction_id=prediction_id):
                self.session.response = FakeResponse(payload={"data": [{
                    "id": prediction_id, "broadcaster_id": "123", "title": "Question?",
                    "status": "ACTIVE", "outcomes": [{"title": "Yes"}, {"title": "No"}],
                }]})
                with self.assertRaises(TwitchHelixMutationUnknownError):
                    self.client.create_prediction("123", "Question?", ["Yes", "No"], 300, "token")
                self.assertTrue(self.session.response.closed)

    def test_create_prediction_rejects_invalid_access_token_before_request(self):
        for token in ("bad token", "bad\\ntoken", "token\\x7f", "tökén"):
            with self.subTest(token=token), self.assertRaises(ValueError):
                self.client.create_prediction("123", "Question?", ["Yes", "No"], 300, token)
        self.assertEqual(self.session.calls, [])

    def test_create_prediction_marks_server_error_unknown(self):
        self.session.response = FakeResponse(status=503)
        with self.assertRaises(TwitchHelixMutationUnknownError):
            self.client.create_prediction("123", "Question?", ["Yes", "No"], 300, "token")
        self.assertEqual(len(self.session.calls), 1)
        self.assertTrue(self.session.response.closed)

    def test_resolve_prediction_rejects_malformed_identifiers_and_tokens(self):
        for prediction_id, outcome_id, token in (
            ("bad/id", "outcome-1", "token"),
            ("prediction-1", "bad/id", "token"),
            ("prediction-1", "outcome-1", "bad token"),
            ("prediction-1", "outcome-1", "bad\\ntoken"),
            ("prediction-1", "outcome-1", "tökén"),
        ):
            with self.subTest(prediction_id=prediction_id, outcome_id=outcome_id, token=token):
                with self.assertRaises(ValueError):
                    self.client.resolve_prediction("123", prediction_id, outcome_id, token)
        self.assertEqual(self.session.calls, [])

    def test_cancel_prediction_rejects_malformed_prediction_id(self):
        with self.assertRaises(ValueError):
            self.client.resolve_prediction("123", "bad/id", None, "token", cancel=True)
        self.assertEqual(self.session.calls, [])

    def test_resolve_and_cancel_prediction_verify_terminal_state(self):
        self.session.response = FakeResponse(payload={"data": [{
            "id": "prediction-1", "broadcaster_id": "123", "status": "RESOLVED"}]})
        resolved = self.client.resolve_prediction("123", "prediction-1", "outcome-1", "token")
        self.assertEqual(resolved["status"], "RESOLVED")
        self.assertEqual(self.session.calls[-1][2]["json"], {
            "broadcaster_id": "123", "id": "prediction-1",
            "status": "RESOLVED", "winning_outcome_id": "outcome-1"})
        self.session.response = FakeResponse(payload={"data": [{
            "id": "prediction-1", "broadcaster_id": "123", "status": "CANCELED"}]})
        canceled = self.client.resolve_prediction("123", "prediction-1", None, "token", cancel=True)
        self.assertEqual(canceled["status"], "CANCELED")
        self.assertEqual(self.session.calls[-1][2]["json"], {
            "broadcaster_id": "123", "id": "prediction-1", "status": "CANCELED"})
        self.assertTrue(self.session.response.closed)

    def test_resolve_prediction_rejects_mismatched_acknowledgement_as_unknown(self):
        self.session.response = FakeResponse(payload={"data": [{
            "id": "another-id", "broadcaster_id": "123", "status": "RESOLVED"}]})
        with self.assertRaises(TwitchHelixMutationUnknownError):
            self.client.resolve_prediction("123", "prediction-1", "outcome-1", "token")
        self.assertTrue(self.session.response.closed)

    def test_get_streams_requires_numeric_broadcaster_ids_before_request(self):
        for value in ("abc", "123\\n", "9" * 33):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    self.client.get_streams(user_ids=[value])
        self.assertEqual(self.session.calls, [])

    def test_get_streams_rejects_malformed_stream_identity_and_category_metadata(self):
        base = {
            "user_id": "123", "id": "987654321", "started_at": "2026-12-27T00:00:00Z",
            "viewer_count": 1, "user_login": "someuser", "user_name": "SomeUser",
            "game_id": "509658", "game_name": "Just Chatting", "title": "Live",
            "language": "en", "type": "live", "tags": [], "is_mature": False,
        }
        for changes in (
            {"id": "bad\\ud800id"}, {"game_id": "not-numeric"}, {"type": "vod"},
            {"user_id": "999"}, {"id": "not-numeric"},
            {"user_login": "invalid login"}, {"user_login": "x" * 26},
            {"game_id": "", "game_name": "Just Chatting"},
            {"game_id": "509658", "game_name": ""},
        ):
            with self.subTest(changes=changes):
                self.session.response = FakeResponse(payload={"data": [{**base, **changes}]})
                with self.assertRaises(TwitchHelixRequestError):
                    self.client.get_streams(user_ids=["123"])
                self.assertTrue(self.session.response.closed)

    def test_get_streams_rejects_malformed_broadcaster_login(self):
        base = {
            "user_id": "123", "id": "987654321", "started_at": "2026-12-27T00:00:00Z",
            "viewer_count": 1, "user_login": "someuser", "user_name": "SomeUser",
            "game_id": "", "game_name": "", "title": "Live", "language": "en",
            "type": "live", "tags": [], "is_mature": False,
        }
        for login in ("", "two words", "a" * 26, "bad\\nlogin"):
            with self.subTest(login=login):
                self.session.response = FakeResponse(payload={"data": [{**base, "user_login": login}]})
                with self.assertRaises(TwitchHelixRequestError):
                    self.client.get_streams(user_ids=["123"])
                self.assertTrue(self.session.response.closed)

    def test_get_streams_rejects_duplicate_stream_ids(self):
        base = {
            "user_id": "123", "id": "987654321", "started_at": "2026-12-27T00:00:00Z",
            "viewer_count": 1, "user_login": "someuser", "user_name": "SomeUser",
            "game_id": "", "game_name": "", "title": "Live", "language": "en",
            "type": "live", "tags": [], "is_mature": False,
        }
        second = {**base, "user_id": "456", "user_login": "otheruser", "user_name": "OtherUser"}
        self.session.response = FakeResponse(payload={"data": [base, second]})
        with self.assertRaises(TwitchHelixRequestError):
            self.client.get_streams(user_ids=["123", "456"])
        self.assertTrue(self.session.response.closed)

    def test_get_streams_accepts_both_category_fields_empty(self):
        self.session.response = FakeResponse(payload={"data": [{
            "user_id": "123", "id": "987654321", "started_at": "2026-12-27T00:00:00Z",
            "viewer_count": 0, "user_login": "someuser", "user_name": "SomeUser",
            "game_id": "", "game_name": "", "title": "", "language": "en",
            "type": "live", "tags": [], "is_mature": False,
        }]})
        result = self.client.get_streams(user_ids=["123"])
        self.assertEqual(result[0]["game_id"], "")
        self.assertEqual(result[0]["game_name"], "")

    def test_get_streams_accepts_valid_live_stream_metadata(self):
        self.session.response = FakeResponse(payload={"data": [{
            "user_id": "123", "id": "987654321", "started_at": "2026-12-27T00:00:00Z",
            "viewer_count": 12, "user_login": "someuser", "user_name": "SomeUser",
            "game_id": "509658", "game_name": "Just Chatting", "title": "Live",
            "language": "en", "type": "live", "tags": ["English"], "is_mature": False,
        }]})
        result = self.client.get_streams(user_ids=["123"])
        self.assertEqual(result[0]["stream_id"], "987654321")
        self.assertEqual(result[0]["game_id"], "509658")

    def test_end_poll_requires_verified_terminated_acknowledgement(self):
        self.session.response = FakeResponse(status=200, payload={"data": [{
            "id": "poll-123", "broadcaster_id": "123", "status": "TERMINATED"}]})
        result = self.client.end_poll("123", "poll-123", "broadcaster-token")
        self.assertEqual(result, {"poll_id": "poll-123", "broadcaster_id": "123", "status": "TERMINATED"})
        method, url, call = self.session.calls[0]
        self.assertEqual((method, url), ("PATCH", "https://api.twitch.tv/helix/polls"))
        self.assertEqual(call["params"], [("broadcaster_id", "123"), ("id", "poll-123"), ("status", "TERMINATED")])
        self.assertTrue(self.session.response.closed)

    def test_end_poll_marks_ambiguous_server_failure_without_retry(self):
        self.session.response = FakeResponse(status=503)
        with self.assertRaises(TwitchHelixMutationUnknownError):
            self.client.end_poll("123", "poll-123", "broadcaster-token")
        self.assertEqual(len(self.session.calls), 1)
        self.assertTrue(self.session.response.closed)


    def test_create_poll_posts_broadcaster_payload_and_validates_acknowledgement(self):
        self.session.response = FakeResponse(status=200, payload={"data": [{
            "id": "poll-123", "broadcaster_id": "123", "title": "Choose",
            "choices": [{"title": "A"}, {"title": "B"}], "status": "ACTIVE"}]})
        result = self.client.create_poll("123", "Choose", ["A", "B"], 90, "broadcaster-token")
        self.assertEqual(result["poll_id"], "poll-123")
        method, url, call = self.session.calls[0]
        self.assertEqual((method, url), ("POST", "https://api.twitch.tv/helix/polls"))
        self.assertEqual(call["json"], {"broadcaster_id": "123", "title": "Choose",
            "choices": [{"title": "A"}, {"title": "B"}], "duration": 90})
        self.assertEqual(call["headers"]["Authorization"], "Bearer broadcaster-token")
        self.assertFalse(call["allow_redirects"])
        self.assertTrue(self.session.response.closed)

    def test_create_poll_normalizes_choices_and_validates_acknowledgement_identity(self):
        self.session.response = FakeResponse(status=200, payload={"data": [{
            "id": "poll_123", "broadcaster_id": "123", "title": "Choose",
            "choices": [{"title": "A"}, {"title": "B"}], "status": "ACTIVE"}]})
        result = self.client.create_poll("123", " Choose ", [" A ", "B"], 90, "token")
        self.assertEqual(result["poll_id"], "poll_123")
        self.assertEqual(self.session.calls[0][2]["json"]["choices"],
                         [{"title": "A"}, {"title": "B"}])
        self.assertTrue(self.session.response.closed)

    def test_create_poll_rejects_malformed_acknowledgement_and_token(self):
        for poll_id, status in (("bad/id", "ACTIVE"), ("x" * 129, "ACTIVE"),
                                ("poll-1", "UNKNOWN"), ("poll-1", None)):
            with self.subTest(poll_id=poll_id, status=status):
                self.session.response = FakeResponse(status=200, payload={"data": [{
                    "id": poll_id, "broadcaster_id": "123", "title": "Choose",
                    "choices": [{"title": "A"}, {"title": "B"}], "status": status}]})
                with self.assertRaises(TwitchHelixMutationUnknownError):
                    self.client.create_poll("123", "Choose", ["A", "B"], 90, "token")
                self.assertTrue(self.session.response.closed)
        for token in ("bad token", "bad\\ntoken", "token\\x7f", "tökén"):
            with self.subTest(token=token), self.assertRaises(ValueError):
                self.client.create_poll("123", "Choose", ["A", "B"], 90, token)
        self.assertEqual(len(self.session.calls), 4)

    def test_create_poll_rejects_bad_input_and_marks_ambiguous_server_failure(self):
        for args in (("bad", "x", ["A", "B"], 60), ("123", "x", ["A"], 60),
                     ("123", "x", ["A", "A"], 60), ("123", "x", ["A", "B"], 14)):
            with self.subTest(args=args):
                with self.assertRaises(ValueError): self.client.create_poll(*args, "token")
        self.assertEqual(self.session.calls, [])
        self.session.response = FakeResponse(status=503)
        with self.assertRaises(TwitchHelixMutationUnknownError):
            self.client.create_poll("123", "Choose", ["A", "B"], 60, "token")
        self.assertEqual(len(self.session.calls), 1)
        self.assertTrue(self.session.response.closed)


    def test_all_remaining_helix_mutation_timeouts_are_ambiguous_without_retry(self):
        operations = (
            ("clip", lambda: self.client.create_clip("123", "broadcaster-token")),
            ("marker", lambda: self.client.create_stream_marker("123", "broadcaster-token")),
            ("category", lambda: self.client.update_channel_category(
                "123", "509658", "broadcaster-token")),
            ("branded_content", lambda: self.client.update_channel_branded_content(
                "123", True, "broadcaster-token")),
        )
        for name, operation in operations:
            for status in (408, 425):
                with self.subTest(operation=name, status=status):
                    response = FakeResponse(status=status)
                    self.session.response = response
                    before = len(self.session.calls)
                    with self.assertRaises(TwitchHelixMutationUnknownError):
                        operation()
                    self.assertEqual(len(self.session.calls) - before, 1)
                    self.assertTrue(response.closed)

    def test_create_stream_marker_validates_acknowledgement_and_never_retries(self):
        self.session.response=FakeResponse(status=200,payload={"data":[{"id":"marker123","created_at":"2026-12-27T00:00:00Z","position_seconds":42,"description":"Milestone"}]})
        result=self.client.create_stream_marker("123","broadcaster-token","Milestone")
        self.assertEqual(result["marker_id"],"marker123")
        self.assertEqual(result["position_seconds"],42)
        method,url,call=self.session.calls[0]
        self.assertEqual((method,url),("POST","https://api.twitch.tv/helix/streams/markers"))
        self.assertEqual(call["json"],{"user_id":"123","description":"Milestone"})
        self.assertFalse(call["allow_redirects"])
        self.assertTrue(self.session.response.closed)

    def test_create_stream_marker_rejects_invalid_acknowledgement_metadata(self):
        valid = {"id": "marker123", "created_at": "2026-12-27T00:00:00Z",
                 "position_seconds": 42, "description": "Milestone"}
        invalid_records = (
            {**valid, "id": "bad marker"},
            {**valid, "created_at": "2026-12-27T00:00:00"},
            {**valid, "created_at": "2026-12-27T00:00:00+99:99"},
            {**valid, "position_seconds": True},
            {**valid, "position_seconds": -1},
            {**valid, "description": "bad\\ntext"},
        )
        for record in invalid_records:
            with self.subTest(record=record):
                self.session.response = FakeResponse(status=200, payload={"data": [record]})
                with self.assertRaises(TwitchHelixMutationUnknownError):
                    self.client.create_stream_marker("123", "broadcaster-token")
                self.assertTrue(self.session.response.closed)
        self.assertEqual(len(self.session.calls), len(invalid_records))

    def test_create_stream_marker_server_failure_is_unknown_without_retry(self):
        self.session.response=FakeResponse(status=503)
        with self.assertRaises(TwitchHelixMutationUnknownError): self.client.create_stream_marker("123","broadcaster-token")
        self.assertEqual(len(self.session.calls),1)
        self.assertTrue(self.session.response.closed)

    def test_create_clip_returns_validated_identity_and_closes_response(self):
        self.session.response=FakeResponse(status=202,payload={"data":[{"id":"clip123","edit_url":"https://clips.twitch.tv/clip123/edit"}]})
        result=self.client.create_clip("123","broadcaster-token",has_delay=True)
        self.assertEqual(result["clip_id"],"clip123")
        self.assertEqual(result["broadcaster_id"],"123")
        method,url,call=self.session.calls[0]
        self.assertEqual((method,url),("POST","https://api.twitch.tv/helix/clips"))
        self.assertEqual(call["params"],[("broadcaster_id","123"),("has_delay","true")])
        self.assertFalse(call["allow_redirects"])
        self.assertTrue(self.session.response.closed)

    def test_create_clip_rejects_untrusted_or_mismatched_edit_urls(self):
        for edit_url in (
            "http://clips.twitch.tv/clip123/edit",
            "https://clips.twitch.tv.evil.example/clip123/edit",
            "https://user@clips.twitch.tv/clip123/edit",
            "https://clips.twitch.tv/other/edit",
            "https://clips.twitch.tv/clip123/edit?next=https://evil.example",
            "https://clips.twitch.tv/clip123/edit#fragment",
            "https://clips.twitch.tv:443/clip123/edit",
        ):
            with self.subTest(edit_url=edit_url):
                self.session.response = FakeResponse(status=202, payload={"data": [
                    {"id": "clip123", "edit_url": edit_url}]})
                with self.assertRaises(TwitchHelixMutationUnknownError):
                    self.client.create_clip("123", "broadcaster-token")
                self.assertTrue(self.session.response.closed)
        self.assertEqual(len(self.session.calls), 7)

    def test_create_clip_marks_server_failure_unknown_without_retry(self):
        self.session.response=FakeResponse(status=503)
        with self.assertRaises(TwitchHelixMutationUnknownError):
            self.client.create_clip("123","broadcaster-token")
        self.assertEqual(len(self.session.calls),1)
        self.assertTrue(self.session.response.closed)

    def test_update_channel_language_uses_broadcaster_token(self):
        self.session.response = FakeResponse(status=204)
        self.assertTrue(self.client.update_channel_language("123", "en", "broadcaster-token"))
        method, url, call = self.session.calls[0]
        self.assertEqual((method, url), ("PATCH", "https://api.twitch.tv/helix/channels"))
        self.assertEqual(call["params"], [("broadcaster_id", "123")])
        self.assertEqual(call["json"], {"broadcaster_language": "en"})
        self.assertEqual(call["headers"]["Authorization"], "Bearer broadcaster-token")
        self.assertFalse(call["allow_redirects"])
        self.assertTrue(self.session.response.closed)

    def test_update_channel_language_rejects_invalid_values_before_request(self):
        for language in ("EN", "english", "e", "eng ", " bad", "bad\\n", None):
            with self.subTest(language=language), self.assertRaises(ValueError):
                self.client.update_channel_language("123", language, "broadcaster-token")
        self.assertEqual(self.session.calls, [])

    def test_channel_mutation_tokens_reject_non_ascii_for_remaining_operations(self):
        for token in ("bad token", "bad\\ntoken", "token\\x7f", "tökén"):
            with self.subTest(token=token), self.assertRaises(ValueError):
                self.client.update_channel_language("123", "en", token)
            with self.subTest(token=token), self.assertRaises(ValueError):
                self.client.update_channel_tags("123", ["English"], token)
            with self.subTest(token=token), self.assertRaises(ValueError):
                self.client.update_channel_category("123", "456", token)
            with self.subTest(token=token), self.assertRaises(ValueError):
                self.client.update_channel_branded_content("123", True, token)
        self.assertEqual(self.session.calls, [])

    def test_update_channel_language_marks_server_failure_unknown(self):
        for token in ("bad token", "bad\\ntoken", "token\\x7f", "tökén"):
            with self.subTest(token=token), self.assertRaises(ValueError):
                self.client.update_channel_language("123", "en", token)
        self.assertEqual(self.session.calls, [])

        self.session.response = FakeResponse(status=503)
        with self.assertRaises(TwitchHelixMutationUnknownError):
            self.client.update_channel_language("123", "en", "broadcaster-token")
        self.assertEqual(len(self.session.calls), 1)
        self.assertTrue(self.session.response.closed)

    def test_update_channel_tags_uses_broadcaster_token_and_replaces_tags(self):
        self.session.response = FakeResponse(status=204)
        self.assertTrue(self.client.update_channel_tags("123", ["English", "Cozy"], "broadcaster-token"))
        method, url, call = self.session.calls[0]
        self.assertEqual((method, url), ("PATCH", "https://api.twitch.tv/helix/channels"))
        self.assertEqual(call["params"], [("broadcaster_id", "123")])
        self.assertEqual(call["json"], {"tags": ["English", "Cozy"]})
        self.assertEqual(call["headers"]["Authorization"], "Bearer broadcaster-token")
        self.assertFalse(call["allow_redirects"])
        self.assertTrue(self.session.response.closed)

    def test_update_channel_tags_rejects_invalid_values_before_request(self):
        invalid = [
            "English", [" "], ["x" * 26], ["one", "ONE"], ["tag"] * 11,
            ["bad\\nvalue"], None,
        ]
        for tags in invalid:
            with self.subTest(tags=tags):
                with self.assertRaises(ValueError):
                    self.client.update_channel_tags("123", tags, "broadcaster-token")
        self.assertEqual(self.session.calls, [])

    def test_update_channel_tags_marks_server_failure_unknown(self):
        for token in ("bad token", "bad\\ntoken", "token\\x7f", "tökén"):
            with self.subTest(token=token), self.assertRaises(ValueError):
                self.client.update_channel_tags("123", ["English"], token)
        self.assertEqual(self.session.calls, [])

        self.session.response = FakeResponse(status=503)
        with self.assertRaises(TwitchHelixMutationUnknownError):
            self.client.update_channel_tags("123", ["English"], "broadcaster-token")
        self.assertEqual(len(self.session.calls), 1)
        self.assertTrue(self.session.response.closed)

    def test_update_channel_category_rejects_non_ascii_or_control_token(self):
        for token in ("bad token", "bad\\ntoken", "token\\x7f", "tökén"):
            with self.subTest(token=token), self.assertRaises(ValueError):
                self.client.update_channel_category("123", "456", token)
        self.assertEqual(self.session.calls, [])

    def test_update_channel_category_uses_game_id_and_broadcaster_token(self):
        self.session.response = FakeResponse(status=204)
        self.assertTrue(self.client.update_channel_category("123", "509658", "broadcaster-token"))
        method, url, call = self.session.calls[0]
        self.assertEqual((method, url), ("PATCH", "https://api.twitch.tv/helix/channels"))
        self.assertEqual(call["params"], [("broadcaster_id", "123")])
        self.assertEqual(call["json"], {"game_id": "509658"})
        self.assertEqual(call["headers"]["Authorization"], "Bearer broadcaster-token")
        self.assertFalse(call["allow_redirects"])
        self.assertTrue(self.session.response.closed)

    def test_resolve_game_id_requires_one_exact_match(self):
        self.session.response = FakeResponse(payload={"data": [
            {"id": "509658", "name": "Just Chatting"},
            {"id": "509659", "name": "Just Chatting Extra"},
        ]})
        self.assertEqual(self.client.resolve_game_id("just chatting"), {
            "game_id": "509658", "game_name": "Just Chatting",
        })
        self.assertEqual(self.session.calls[0][0], "https://api.twitch.tv/helix/games")
        self.assertEqual(self.session.calls[0][1]["params"], [("name", "just chatting")])

    def test_resolve_game_id_rejects_invalid_input_before_request(self):
        for name in ("bad\\nname", "bad\\x7fname", "bad\\ud800name", " " * 3, "x" * 101, None):
            with self.subTest(name=name):
                with self.assertRaises(ValueError):
                    self.client.resolve_game_id(name)
        self.assertEqual(self.session.calls, [])

    def test_resolve_game_id_rejects_malformed_response_text_and_closes_response(self):
        for name in ("", "bad\\nname", "bad\\ud800name", "x" * 101):
            with self.subTest(name=name):
                self.session.response = FakeResponse(payload={"data": [{"id": "123", "name": name}]})
                with self.assertRaises(TwitchHelixRequestError):
                    self.client.resolve_game_id("Game")
                self.assertTrue(self.session.response.closed)

    def test_resolve_game_id_closes_response_after_success(self):
        self.session.response = FakeResponse(payload={"data": [{"id": "123", "name": "Game"}]})
        self.assertEqual(self.client.resolve_game_id("Game"), {"game_id": "123", "game_name": "Game"})
        self.assertTrue(self.session.response.closed)

    def test_resolve_game_id_rejects_ambiguous_exact_matches(self):
        self.session.response = FakeResponse(payload={"data": [
            {"id": "1", "name": "Game"}, {"id": "2", "name": "Game"},
        ]})
        with self.assertRaises(LookupError):
            self.client.resolve_game_id("Game")

    def test_update_channel_category_marks_server_failure_unknown_without_retry(self):
        self.session.response = FakeResponse(status=503)
        with self.assertRaises(TwitchHelixMutationUnknownError):
            self.client.update_channel_category("123", "509658", "broadcaster-token")
        self.assertEqual(len(self.session.calls), 1)
        self.assertTrue(self.session.response.closed)

    def test_update_channel_branded_content_uses_explicit_boolean_and_broadcaster_token(self):
        for enabled in (True,False):
            self.session.response=FakeResponse(status=204)
            self.assertTrue(self.client.update_channel_branded_content("123",enabled,"broadcaster-token"))
            method,url,call=self.session.calls[-1]
            self.assertEqual((method,url),("PATCH","https://api.twitch.tv/helix/channels"))
            self.assertEqual(call["json"],{"is_branded_content":enabled})
            self.assertEqual(call["headers"]["Authorization"],"Bearer broadcaster-token")
            self.assertFalse(call["allow_redirects"])
            self.assertTrue(self.session.response.closed)

    def test_update_channel_branded_content_rejects_invalid_tokens_before_request(self):
        for token in ("bad token", "bad\\ntoken", "token\\x7f", "tökén"):
            with self.subTest(token=token), self.assertRaises(ValueError):
                self.client.update_channel_branded_content("123", True, token)
        self.assertEqual(self.session.calls, [])

    def test_update_channel_branded_content_conflict_and_server_failure(self):
        self.session.response=FakeResponse(status=409)
        with self.assertRaises(TwitchHelixRequestError): self.client.update_channel_branded_content("123",True,"token")
        self.session.response=FakeResponse(status=503)
        with self.assertRaises(TwitchHelixMutationUnknownError): self.client.update_channel_branded_content("123",True,"token")
        self.assertEqual(len(self.session.calls),2)

    def test_get_channel_info_rejects_partial_or_malformed_category_metadata(self):
        base = {"broadcaster_id": "123", "broadcaster_name": "SomeUser"}
        for metadata in (
            {"game_id": "509658"},
            {"game_name": "Just Chatting"},
            {"game_id": "not-numeric", "game_name": "Just Chatting"},
        ):
            with self.subTest(metadata=metadata):
                self.session.response = FakeResponse(payload={"data": [{**base, **metadata}]})
                with self.assertRaises(TwitchHelixRequestError):
                    self.client.get_channel_info("123")
                self.assertTrue(self.session.response.closed)

    def test_get_channel_info_normalizes_helix_classification_label_objects_for_readback(self):
        self.session.response = FakeResponse(payload={"data": [{
            "broadcaster_id": "123", "broadcaster_name": "SomeUser",
            "broadcaster_language": "en", "game_id": "509658",
            "game_name": "Just Chatting", "title": "Live", "delay": 0,
            "tags": ["English"],
            "content_classification_labels": [
                {"id": "Profanity", "name": "Profanity"},
                {"id": "ViolentGraphic", "name": "Violent Graphic"},
            ],
            "is_branded_content": False,
        }]})
        info = self.client.get_channel_info("123")
        self.assertEqual(info.content_classification_labels, ("Profanity", "ViolentGraphic"))
        self.assertEqual(self.session.calls[0][1]["params"], [("broadcaster_id", "123")])
        self.assertTrue(self.session.response.closed)

    def test_get_channel_info_rejects_duplicate_or_malformed_classification_labels(self):
        base = {"broadcaster_id": "123", "broadcaster_name": "SomeUser"}
        for labels in (
            [{"id": "Profanity", "name": "Profanity"}, {"id": "Profanity", "name": "Duplicate"}],
            [{"id": "", "name": "Missing ID"}],
            [{"id": "Profanity", "name": "Bad\\nName"}],
        ):
            with self.subTest(labels=labels):
                self.session.response = FakeResponse(payload={"data": [{**base, "content_classification_labels": labels}]})
                with self.assertRaises(TwitchHelixRequestError):
                    self.client.get_channel_info("123")
                self.assertTrue(self.session.response.closed)

    def test_update_channel_content_classification_labels_sends_explicit_states(self):
        labels = {"DrugsIntoxication": True, "Profanity": False}
        self.session.response = FakeResponse(status=204)
        self.assertTrue(self.client.update_channel_content_classification_labels(
            "123", labels, "broadcaster-token"
        ))
        method, url, call = self.session.calls[0]
        self.assertEqual((method, url), ("PATCH", "https://api.twitch.tv/helix/channels"))
        self.assertEqual(call["params"], [("broadcaster_id", "123")])
        self.assertEqual(call["json"], {"content_classification_labels": [
            {"id": "DrugsIntoxication", "is_enabled": True},
            {"id": "Profanity", "is_enabled": False},
        ]})
        self.assertEqual(call["headers"]["Authorization"], "Bearer broadcaster-token")
        self.assertFalse(call["allow_redirects"])
        self.assertTrue(self.session.response.closed)

    def test_update_channel_content_classification_labels_rejects_invalid_values(self):
        for labels in ({}, {"UnknownLabel": True}, {"Profanity": 1}, {"Profanity": True, "x": False}):
            with self.subTest(labels=labels):
                with self.assertRaises(ValueError):
                    self.client.update_channel_content_classification_labels(
                        "123", labels, "broadcaster-token"
                    )
        self.assertEqual(self.session.calls, [])

    def test_update_channel_content_classification_labels_marks_ambiguous_outcome(self):
        self.session.response = FakeResponse(status=503)
        with self.assertRaises(TwitchHelixMutationUnknownError):
            self.client.update_channel_content_classification_labels(
                "123", {"Profanity": True}, "broadcaster-token"
            )
        self.assertEqual(len(self.session.calls), 1)
        self.assertTrue(self.session.response.closed)

    def test_update_channel_title_uses_broadcaster_token_and_closes_response(self):
        self.session.response = FakeResponse(status=204)
        self.assertTrue(self.client.update_channel_title("123", "A new title", "broadcaster-token"))
        method, url, call = self.session.calls[0]
        self.assertEqual(method, "PATCH")
        self.assertEqual(url, "https://api.twitch.tv/helix/channels")
        self.assertEqual(call["params"], [("broadcaster_id", "123")])
        self.assertEqual(call["json"], {"title": "A new title"})
        self.assertEqual(call["headers"]["Authorization"], "Bearer broadcaster-token")
        self.assertTrue(call["stream"])
        self.assertTrue(self.session.response.closed)

    def test_update_channel_title_marks_server_failure_as_unknown_and_never_retries(self):
        self.session.response = FakeResponse(status=503)
        with self.assertRaises(TwitchHelixMutationUnknownError):
            self.client.update_channel_title("123", "A new title", "broadcaster-token")
        self.assertEqual(len(self.session.calls), 1)
        self.assertTrue(self.session.response.closed)

    def test_update_channel_title_rejects_invalid_input_before_request(self):
        for broadcaster_id, title in (("x", "valid"), ("123", ""), ("123", "x" * 141), ("123", "bad\nvalue")):
            with self.subTest(broadcaster_id=broadcaster_id, title=title):
                with self.assertRaises(ValueError):
                    self.client.update_channel_title(broadcaster_id, title, "broadcaster-token")
        self.assertEqual(self.session.calls, [])

    def test_update_channel_title_transport_error_is_unknown(self):
        with patch.object(self.session, "patch", side_effect=requests.ConnectionError):
            with self.assertRaises(TwitchHelixMutationUnknownError):
                self.client.update_channel_title("123", "A new title", "broadcaster-token")

    def test_get_ad_schedule_uses_broadcaster_grant_and_validates_schedule(self):
        self.session.response = FakeResponse(payload={"data": [{
            "next_ad_at": 1798639800, "last_ad_at": 1798636200,
            "snooze_refresh_at": 1798640000, "duration": 90,
            "preroll_free_time": 0, "snooze_count": 1,
        }]})
        result = self.client.get_ad_schedule("123", "broadcaster-token")
        self.assertEqual(result["next_ad_at"], 1798639800)
        self.assertEqual(result["duration"], 90)
        url, call = self.session.calls[0]
        self.assertEqual(url, "https://api.twitch.tv/helix/channels/ads")
        self.assertEqual(call["params"], [("broadcaster_id", "123")])
        self.assertEqual(call["headers"]["Authorization"], "Bearer broadcaster-token")
        self.assertTrue(call["stream"])
        self.assertTrue(self.session.response.closed)

    def test_get_ad_schedule_fails_closed_for_missing_scope_and_invalid_response(self):
        self.session.response = FakeResponse(status=403)
        with self.assertRaises(TwitchHelixAuthorizationError):
            self.client.get_ad_schedule("123", "broadcaster-token")
        self.assertTrue(self.session.response.closed)
        self.session.response = FakeResponse(payload={"data": [{
            "next_ad_at": -1, "duration": 90,
        }]})
        with self.assertRaises(TwitchHelixRequestError):
            self.client.get_ad_schedule("123", "broadcaster-token")
        self.assertTrue(self.session.response.closed)

    def test_get_streams_returns_only_validated_current_stream_fields(self):
        self.session.response = FakeResponse(payload={"data": [{
            "id": "987654321", "user_id": "123", "started_at": "2026-12-23T12:00:00Z",
            "user_login": "broadcaster", "title": "private extra fields are ignored",
        }]})
        streams = self.client.get_streams(user_ids=["123"])
        self.assertEqual(streams, [{
            "user_id": "123", "stream_id": "987654321",
            "started_at": "2026-12-23T12:00:00Z",
        }])
        url, call = self.session.calls[0]
        self.assertEqual(url, "https://api.twitch.tv/helix/streams")
        self.assertEqual(call["params"], [("user_id", "123")])
        self.assertTrue(call["stream"])
        self.assertTrue(self.session.response.closed)
        self.assertEqual(call["headers"]["Authorization"], "Bearer app-token")
        self.assertTrue(call["stream"])
        self.assertTrue(self.session.response.closed)

    def test_get_streams_empty_data_means_authoritative_offline(self):
        self.session.response = FakeResponse(payload={"data": []})
        self.assertEqual(self.client.get_streams(user_ids=["123"]), [])

    def test_get_streams_rejects_mismatched_or_incomplete_records(self):
        self.session.response = FakeResponse(payload={"data": [{
            "id": "987654321", "user_id": "other", "started_at": "2026-12-23T12:00:00Z",
        }]})
        with self.assertRaises(TwitchHelixRequestError):
            self.client.get_streams(user_ids=["123"])

    def test_get_streams_auth_failure_invalidates_app_token(self):
        self.session.response = FakeResponse(status=401)
        with self.assertRaises(TwitchHelixAuthenticationError):
            self.client.get_streams(user_ids=["123"])
        self.assertEqual(self.tokens.invalidated, 1)
        self.assertEqual(self.tokens.rejected_tokens, ["app-token"])

    def test_lookup_maps_identity_and_uses_required_headers(self):
        user = self.client.resolve_viewer("SomeUser")
        self.assertEqual((user.user_id, user.login, user.display_name), ("123", "someuser", "SomeUser"))
        self.assertEqual(user.provider, "twitch")
        url, call = self.session.calls[0]
        self.assertEqual(url, USERS_URL)
        self.assertEqual(call["headers"], {
            "Authorization": "Bearer app-token", "Client-Id": "client-id"
        })
        self.assertEqual(call["params"], [("login", "SomeUser")])
        self.assertTrue(call["stream"])
        self.assertTrue(self.session.response.closed)
        self.assertNotIn("email", user.__dict__)

    def test_batch_ids_and_logins_are_encoded_as_repeated_params(self):
        self.client.get_users(logins=["alpha", "beta"], user_ids=["1"])
        self.assertEqual(self.session.calls[0][1]["params"], [
            ("login", "alpha"), ("login", "beta"), ("id", "1")
        ])

    def test_empty_data_is_not_found(self):
        self.session.response = FakeResponse(payload={"data": []})
        self.assertIsNone(self.client.resolve_viewer("missing"))

    def test_transient_application_token_failure_is_exposed_as_retryable_helix_error(self):
        class TemporarilyUnavailableTokens(FakeTokenProvider):
            def get_access_token(self):
                raise TwitchTokenTransientError("sanitized token outage")
        client = TwitchHelixClient(
            "client-id", TemporarilyUnavailableTokens(), session=self.session
        )
        with self.assertRaises(TwitchHelixTransientError):
            client.get_users(logins=["someuser"])
        self.assertEqual(self.session.calls, [])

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
        self.assertEqual(self.tokens.rejected_tokens, ["app-token"])

    def test_rate_limit_and_server_errors_are_distinguished(self):
        self.session.response = FakeResponse(status=429)
        with self.assertRaises(TwitchHelixRateLimitError):
            self.client.resolve_viewer("viewer")
        self.session.response = FakeResponse(status=503)
        with self.assertRaises(TwitchHelixTransientError):
            self.client.resolve_viewer("viewer")

    def test_other_client_errors_are_rejected_without_body_leak(self):
        self.session.response = FakeResponse(status=403, payload={"message": "secret material"})
        with self.assertRaises(TwitchHelixAuthorizationError) as caught:
            self.client.resolve_viewer("viewer")
        self.assertNotIn("secret material", str(caught.exception))
        self.assertEqual(self.tokens.invalidated, 0)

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


    def test_streamed_oversized_and_interrupted_responses_are_rejected_and_closed(self):
        self.session.response = FakeResponse(chunks=[b"x" * 1_048_577])
        with self.assertRaises(TwitchHelixRequestError):
            self.client.resolve_viewer("viewer")
        self.assertTrue(self.session.response.closed)

        class BrokenResponse(FakeResponse):
            def iter_content(self, chunk_size=4096):
                yield b'{"data":'
                import requests
                raise requests.RequestException("private transport detail")
        self.session.response = BrokenResponse()
        with self.assertRaises(TwitchHelixTransientError) as caught:
            self.client.resolve_viewer("viewer")
        self.assertNotIn("private transport detail", str(caught.exception))
        self.assertTrue(self.session.response.closed)

    def test_non_success_helix_response_is_closed(self):
        self.session.response = FakeResponse(status=403)
        with self.assertRaises(TwitchHelixAuthorizationError):
            self.client.resolve_viewer("viewer")
        self.assertTrue(self.session.response.closed)
    def test_single_profile_lookup_uses_bounded_freshness_cache_and_explicit_clear(self):
        now = [100.0]
        client = TwitchHelixClient(
            "client-id", self.tokens, session=self.session,
            profile_cache_ttl=20, profile_cache_max_entries=2,
            monotonic_clock=lambda: now[0],
        )
        first = client.get_user_profile(login="SomeUser")
        self.assertEqual(first.user_id, "123")
        self.assertEqual(len(self.session.calls), 1)
        self.session.response = FakeResponse(payload={"data": []})
        self.assertEqual(client.get_user_profile(login="SOMEUSER"), first)
        self.assertEqual(len(self.session.calls), 1)
        self.assertEqual(client.get_user_profile(user_id="123"), first)
        self.assertEqual(len(self.session.calls), 1)
        client.clear_user_profile_cache()
        self.assertIsNone(client.get_user_profile(login="someuser"))
        self.assertEqual(len(self.session.calls), 2)
        now[0] += 6
        self.session.response = FakeResponse(payload={"data": [{
            "id": "123", "login": "someuser", "display_name": "SomeUser",
        }]})
        self.assertEqual(client.get_user_profile(login="someuser").user_id, "123")
        self.assertEqual(len(self.session.calls), 3)

    def test_profile_cache_refresh_invalidates_renamed_login_alias(self):
        client = TwitchHelixClient(
            "client-id", self.tokens, session=self.session,
            profile_cache_ttl=30, profile_cache_max_entries=10,
        )
        self.session.response = FakeResponse(payload={"data": [{
            "id": "123", "login": "oldname", "display_name": "Old Name",
        }]})
        old_profile = client.get_user_profile(login="oldname")
        self.assertEqual(old_profile.login, "oldname")

        self.session.response = FakeResponse(payload={"data": [{
            "id": "123", "login": "newname", "display_name": "New Name",
        }]})
        refreshed = client.get_user_profile(user_id="123")
        self.assertEqual(refreshed.login, "newname")

        self.session.response = FakeResponse(payload={"data": []})
        self.assertIsNone(client.get_user_profile(login="oldname"))
        self.assertEqual(len(self.session.calls), 3)

    def test_profile_cache_refresh_invalidates_reassigned_login_alias(self):
        client = TwitchHelixClient(
            "client-id", self.tokens, session=self.session,
            profile_cache_ttl=30, profile_cache_max_entries=10,
        )
        self.session.response = FakeResponse(payload={"data": [{
            "id": "123", "login": "sharedname", "display_name": "First",
        }]})
        first = client.get_user_profile(login="sharedname")
        self.assertEqual(first.user_id, "123")

        self.session.response = FakeResponse(payload={"data": [{
            "id": "456", "login": "sharedname", "display_name": "Second",
        }]})
        second = client.get_user_profile(user_id="456")
        self.assertEqual(second.user_id, "456")

        self.session.response = FakeResponse(payload={"data": [{
            "id": "456", "login": "sharedname", "display_name": "Second",
        }]})
        refreshed = client.get_user_profile(login="sharedname")
        self.assertEqual(refreshed.user_id, "456")
        self.assertEqual(len(self.session.calls), 2)

    def test_profile_cache_clear_fences_inflight_profile_lookup(self):
        import threading

        started = threading.Event()
        release = threading.Event()

        class BlockingSession(FakeSession):
            def get(inner_self, *args, **kwargs):
                started.set()
                if not release.wait(2):
                    raise AssertionError("test response was not released")
                return super(BlockingSession, inner_self).get(*args, **kwargs)

        session = BlockingSession()
        session.response = FakeResponse(payload={"data": [{
            "id": "123", "login": "someuser", "display_name": "Some User",
        }]})
        client = TwitchHelixClient(
            "client-id", self.tokens, session=session, profile_cache_ttl=30,
        )
        result = []
        worker = threading.Thread(
            target=lambda: result.append(client.get_user_profile(login="someuser"))
        )
        worker.start()
        self.assertTrue(started.wait(2))
        client.clear_user_profile_cache()
        release.set()
        worker.join(2)
        self.assertFalse(worker.is_alive())
        self.assertEqual(result[0].user_id, "123")

        session.response = FakeResponse(payload={"data": []})
        self.assertIsNone(client.get_user_profile(login="someuser"))
        self.assertEqual(len(session.calls), 2)

    def test_profile_cache_expires(self):
        now = [0.0]
        client = TwitchHelixClient(
            "client-id", self.tokens, session=self.session,
            profile_cache_ttl=10, profile_cache_max_entries=1,
            monotonic_clock=lambda: now[0],
        )
        client.get_user_profile(login="someuser")
        self.assertEqual(len(self.session.calls), 1)
        now[0] = 11.0
        client.get_user_profile(login="someuser")
        self.assertEqual(len(self.session.calls), 2)

    def test_profile_cache_configuration_is_validated(self):
        for ttl in (True, -1, float("inf"), float("nan"), "30"):
            with self.subTest(ttl=ttl):
                with self.assertRaises(ValueError):
                    TwitchHelixClient("client-id", self.tokens, profile_cache_ttl=ttl)
        for capacity in (True, 0, 10_001, 1.5):
            with self.subTest(capacity=capacity):
                with self.assertRaises(ValueError):
                    TwitchHelixClient("client-id", self.tokens, profile_cache_max_entries=capacity)

    def test_requires_client_id(self):
        with self.assertRaises(ValueError):
            TwitchHelixClient("", self.tokens, session=self.session)

    def test_rejects_control_and_unpaired_surrogate_lookup_values_before_request(self):
        for value in ("viewer\nlogin", "viewer\x7flogin", "viewer\ud800"):
            with self.subTest(value=repr(value)):
                with self.assertRaises(ValueError):
                    self.client.get_users(logins=[value])
                with self.assertRaises(ValueError):
                    self.client.get_streams(user_ids=[value])
        self.assertEqual(self.session.calls, [])

    def test_rejects_control_and_unpaired_surrogate_client_ids(self):
        for value in ("client\nid", "client\x7f", "client\udfff"):
            with self.subTest(value=repr(value)):
                with self.assertRaises(ValueError):
                    TwitchHelixClient(value, self.tokens, session=self.session)
        self.assertEqual(self.session.calls, [])


    def test_lookup_rejects_unbounded_iterable_before_consuming_it(self):
        consumed = []

        def values():
            for index in range(10_000):
                consumed.append(index)
                yield str(index)

        with self.assertRaises(ValueError):
            self.client.get_users(logins=values())
        self.assertEqual(len(consumed), 101)
        self.assertEqual(self.session.calls, [])

    def test_stream_lookup_rejects_unbounded_iterable_before_consuming_it(self):
        consumed = []

        def values():
            for index in range(10_000):
                consumed.append(index)
                yield str(index)

        with self.assertRaises(ValueError):
            self.client.get_streams(user_ids=values())
        self.assertEqual(len(consumed), 101)
        self.assertEqual(self.session.calls, [])


    def test_lookup_rejects_scalar_string_inputs(self):
        with self.assertRaises(ValueError):
            self.client.get_users(logins="someuser")
        with self.assertRaises(ValueError):
            self.client.get_users(user_ids="123")
        self.assertEqual(self.session.calls, [])

    def test_stream_lookup_rejects_scalar_string_inputs(self):
        with self.assertRaises(ValueError):
            self.client.get_streams(user_ids="123")
        self.assertEqual(self.session.calls, [])

    def test_lookup_rejects_non_iterable_and_mapping_inputs(self):
        for value in (123, 12.5, {"login": "someuser"}):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    self.client.get_users(logins=value)
        self.assertEqual(self.session.calls, [])

    def test_stream_lookup_rejects_non_iterable_and_mapping_inputs(self):
        for value in (123, 12.5, {"user_id": "123"}):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    self.client.get_streams(user_ids=value)
        self.assertEqual(self.session.calls, [])

    def test_stream_lookup_rejects_duplicate_broadcaster_records(self):
        self.session.response = FakeResponse(payload={"data": [
            {"id": "987654321", "user_id": "123", "started_at": "2026-12-23T12:00:00Z"},
            {"id": "stream-2", "user_id": "123", "started_at": "2026-12-23T12:01:00Z"},
        ]})
        with self.assertRaises(TwitchHelixRequestError):
            self.client.get_streams(user_ids=["123"])
        self.assertTrue(self.session.response.closed)

    def test_stream_lookup_accepts_opaque_ids_with_zero_and_x_characters(self):
        self.session.get.return_value = response(200, {
            "data": [{
                "id": "0123x4567890",
                "user_id": "123",
                "started_at": "2026-12-23T12:00:00Z",
            }]
        })
        self.assertEqual(
            self.client.get_streams(user_ids=["123"]),
            [{
                "user_id": "123",
                "stream_id": "0123x4567890",
                "started_at": "2026-12-23T12:00:00Z",
            }],
        )

    def test_stream_lookup_rejects_unbounded_or_controlled_stream_ids(self):
        for stream_id in ("", " ", "stream\n1", "x" * 257):
            with self.subTest(stream_id=repr(stream_id)):
                self.session.response = FakeResponse(payload={"data": [{
                    "id": stream_id, "user_id": "123", "started_at": "2026-12-23T12:00:00Z",
                }]})
                with self.assertRaises(TwitchHelixRequestError):
                    self.client.get_streams(user_ids=["123"])
                self.assertTrue(self.session.response.closed)

    def test_stream_lookup_rejects_malformed_timestamps(self):
        for timestamp in ("not-a-timestamp", "2026-99-99T12:00:00Z", "2026-12-23T12:00:00", "2026-12-23 12:00:00Z"):
            with self.subTest(timestamp=timestamp):
                self.session.response = FakeResponse(payload={"data": [{
                    "id": "987654321", "user_id": "123", "started_at": timestamp,
                }]})
                with self.assertRaises(TwitchHelixRequestError):
                    self.client.get_streams(user_ids=["123"])
                self.assertTrue(self.session.response.closed)

    def test_user_lookup_rejects_unrequested_duplicate_and_incomplete_records(self):
        invalid_payloads = [
            {"data": [{"id": "999", "login": "other", "display_name": "Other"}]},
            {"data": [
                {"id": "123", "login": "someuser", "display_name": "SomeUser"},
                {"id": "123", "login": "someuser", "display_name": "SomeUser"},
            ]},
            {"data": [{"id": "123", "login": None, "display_name": "SomeUser"}]},
            {"data": [
                {"id": "123", "login": "someuser", "display_name": "SomeUser"},
                {"id": "456", "login": "SOMEUSER", "display_name": "Some User"},
            ]},
        ]
        for payload in invalid_payloads:
            with self.subTest(payload=payload):
                self.session.response = FakeResponse(payload=payload)
                with self.assertRaises(TwitchHelixRequestError):
                    self.client.get_users(logins=["someuser"])
                self.assertTrue(self.session.response.closed)

    def test_lookup_rejects_duplicate_ids_and_case_insensitive_logins_before_request(self):
        for kwargs in (
            {"logins": ["someuser", "SOMEUSER"]},
            {"user_ids": ["123", "123"]},
        ):
            with self.subTest(kwargs=kwargs):
                with self.assertRaises(ValueError):
                    self.client.get_users(**kwargs)
        with self.assertRaises(ValueError):
            self.client.get_streams(user_ids=["123", "123"])
        self.assertEqual(self.session.calls, [])


    def test_get_custom_rewards_returns_broadcaster_scoped_validated_records(self):
        reward = {
            "id": "reward-1", "broadcaster_id": "123", "title": "Hydrate",
            "prompt": "Take a drink", "cost": 500, "background_color": "#9147FF",
            "is_enabled": True, "is_paused": False, "is_in_stock": True,
            "is_user_input_required": False, "should_redemptions_skip_request_queue": False,
            "is_max_per_stream_enabled": True, "max_per_stream": 10,
            "is_max_per_user_per_stream_enabled": False, "max_per_user_per_stream": 0,
            "is_global_cooldown_enabled": False, "global_cooldown_seconds": 0,
            "redemptions_redeemed_current_stream": 2, "cooldown_expires_at": None,
            "private_field": "must not escape",
        }
        self.response.payload = {"data": [reward]}
        result = self.client.get_custom_rewards("123", "broadcaster-token",
                                                only_manageable_rewards=True)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["id"], "reward-1")
        self.assertEqual(result[0]["title"], "Hydrate")
        self.assertNotIn("private_field", result[0])
        url, kwargs = self.session.calls[0]
        self.assertEqual(url, "https://api.twitch.tv/helix/channel_points/custom_rewards")
        self.assertEqual(kwargs["params"], [("broadcaster_id", "123"),
                                             ("only_manageable_rewards", "true")])
        self.assertEqual(kwargs["headers"]["Authorization"], "Bearer broadcaster-token")
        self.assertTrue(self.response.closed)

    def test_get_custom_rewards_rejects_bad_identity_and_filter_before_request(self):
        for broadcaster_id, token, manageable in (
            ("abc", "token", False), ("123", "", False), ("123", "token", 1),
        ):
            with self.subTest(broadcaster_id=broadcaster_id, manageable=manageable):
                with self.assertRaises(ValueError):
                    self.client.get_custom_rewards(broadcaster_id, token,
                                                    only_manageable_rewards=manageable)
        self.assertEqual(self.session.calls, [])

    def test_get_custom_rewards_rejects_malformed_or_cross_channel_records(self):
        valid = {
            "id": "reward-1", "broadcaster_id": "123", "title": "Hydrate",
            "prompt": "", "cost": 1, "background_color": "#9147FF",
            "is_enabled": True, "is_paused": False, "is_in_stock": True,
            "is_user_input_required": False, "should_redemptions_skip_request_queue": False,
            "is_max_per_stream_enabled": False, "max_per_stream": 0,
            "is_max_per_user_per_stream_enabled": False, "max_per_user_per_stream": 0,
            "is_global_cooldown_enabled": False, "global_cooldown_seconds": 0,
        }
        invalid = (
            [{**valid, "broadcaster_id": "999"}],
            [{**valid, "cost": True}],
            [{**valid, "background_color": "purple"}],
            [{**valid, "is_enabled": 1}],
            [valid, valid],
        )
        for records in invalid:
            with self.subTest(records=records):
                self.response.payload = {"data": records}
                with self.assertRaises(TwitchHelixRequestError):
                    self.client.get_custom_rewards("123", "broadcaster-token")

    def test_get_custom_rewards_rejects_invalid_optional_runtime_fields(self):
        valid = {
            "id": "reward-1", "broadcaster_id": "123", "title": "Hydrate",
            "prompt": "", "cost": 1, "background_color": "#9147FF",
            "is_enabled": True, "is_paused": False, "is_in_stock": True,
            "is_user_input_required": False, "should_redemptions_skip_request_queue": False,
            "is_max_per_stream_enabled": False, "max_per_stream": 0,
            "is_max_per_user_per_stream_enabled": False, "max_per_user_per_stream": 0,
            "is_global_cooldown_enabled": False, "global_cooldown_seconds": 0,
            "redemptions_redeemed_current_stream": 0, "cooldown_expires_at": None,
        }
        invalid = (
            {"redemptions_redeemed_current_stream": True},
            {"redemptions_redeemed_current_stream": -1},
            {"redemptions_redeemed_current_stream": 100_000_001},
            {"cooldown_expires_at": "not-a-date"},
            {"cooldown_expires_at": "2026-12-28T12:00:00"},
            {"cooldown_expires_at": "x" * 81},
            {"cooldown_expires_at": 123},
        )
        for change in invalid:
            with self.subTest(change=change):
                self.response.payload = {"data": [{**valid, **change}]}
                with self.assertRaises(TwitchHelixRequestError):
                    self.client.get_custom_rewards("123", "broadcaster-token")
                self.assertTrue(self.response.closed)

    def test_get_custom_rewards_accepts_timezone_aware_cooldown_and_null_count(self):
        reward = {
            "id": "reward-1", "broadcaster_id": "123", "title": "Hydrate",
            "prompt": "", "cost": 1, "background_color": "#9147FF",
            "is_enabled": True, "is_paused": False, "is_in_stock": True,
            "is_user_input_required": False, "should_redemptions_skip_request_queue": False,
            "is_max_per_stream_enabled": False, "max_per_stream": 0,
            "is_max_per_user_per_stream_enabled": False, "max_per_user_per_stream": 0,
            "is_global_cooldown_enabled": False, "global_cooldown_seconds": 0,
            "redemptions_redeemed_current_stream": None,
            "cooldown_expires_at": "2026-12-28T12:00:00Z",
        }
        self.response.payload = {"data": [reward]}
        result = self.client.get_custom_rewards("123", "broadcaster-token")
        self.assertIsNone(result[0]["redemptions_redeemed_current_stream"])
        self.assertEqual(result[0]["cooldown_expires_at"], "2026-12-28T12:00:00Z")

    def test_get_custom_rewards_maps_broadcaster_authorization_errors(self):
        for status, error in (
            (401, TwitchHelixAuthenticationError),
            (403, TwitchHelixAuthorizationError),
            (429, TwitchHelixRateLimitError),
            (503, TwitchHelixTransientError),
        ):
            with self.subTest(status=status):
                self.response.status_code = status
                with self.assertRaises(error):
                    self.client.get_custom_rewards("123", "broadcaster-token")
                self.assertTrue(self.response.closed)
        self.response.status_code = 200

    def test_get_creator_goals_returns_validated_minimal_goal_records(self):
        goal = {
            "id": "goal-1", "broadcaster_id": "123", "type": "follower",
            "description": "Reach 100 followers", "current_amount": 42,
            "target_amount": 100, "created_at": "2026-12-27T00:00:00Z",
            "extra_private_field": "must not be returned",
        }
        self.response.payload = {"data": [goal]}
        result = self.client.get_creator_goals("123", "broadcaster-token")
        self.assertEqual(result, [{
            "id": "goal-1", "type": "follower", "description": "Reach 100 followers",
            "current_amount": 42, "target_amount": 100, "created_at": "2026-12-27T00:00:00Z",
        }])
        url, kwargs = self.session.calls[0]
        self.assertEqual(url, "https://api.twitch.tv/helix/goals")
        self.assertEqual(kwargs["params"], [("broadcaster_id", "123")])
        self.assertEqual(kwargs["headers"]["Authorization"], "Bearer broadcaster-token")
        self.assertTrue(self.response.closed)

    def test_get_creator_goals_rejects_bad_identity_and_invalid_grant_before_request(self):
        for broadcaster_id, token in (("abc", "token"), ("123", ""), ("9" * 33, "token")):
            with self.subTest(broadcaster_id=broadcaster_id, token=token):
                with self.assertRaises(ValueError):
                    self.client.get_creator_goals(broadcaster_id, token)
        self.assertEqual(self.session.calls, [])

    def test_get_creator_goals_rejects_unexpected_or_invalid_goal_records(self):
        valid = {
            "id": "goal-1", "broadcaster_id": "123", "type": "follower",
            "description": "Goal", "current_amount": 2, "target_amount": 10,
            "created_at": "2026-12-27T00:00:00Z",
        }
        invalid_records = (
            [{**valid, "broadcaster_id": "999"}],
            [{**valid, "type": "unknown"}],
            [{**valid, "current_amount": True}],
            [{**valid, "target_amount": 0}],
            [valid, valid],
        )
        for records in invalid_records:
            with self.subTest(records=records):
                self.response.payload = {"data": records}
                with self.assertRaises(TwitchHelixRequestError):
                    self.client.get_creator_goals("123", "broadcaster-token")

    def test_get_creator_goals_rejects_invalid_timestamp_text_and_numeric_bounds(self):
        valid = {
            "id": "goal-1", "broadcaster_id": "123", "type": "follower",
            "description": "Reach 100 followers", "current_amount": 42,
            "target_amount": 100, "created_at": "2026-12-27T00:00:00Z",
        }
        invalid = (
            {"created_at": "not-a-date"},
            {"created_at": "2026-12-27T00:00:00"},
            {"description": "bad\\ntext"},
            {"description": "bad\\ud800text"},
            {"id": "bad\\x7fid"},
            {"current_amount": -1},
            {"current_amount": 2_147_483_648},
            {"target_amount": 2_147_483_648},
            {"target_amount": True},
        )
        for change in invalid:
            with self.subTest(change=change):
                self.response.payload = {"data": [{**valid, **change}]}
                with self.assertRaises(TwitchHelixRequestError):
                    self.client.get_creator_goals("123", "broadcaster-token")
                self.assertTrue(self.response.closed)

    def test_get_creator_goals_rejects_control_characters_in_access_token(self):
        for token in ("bad token", "bad\\ntoken", "bad\\x7ftoken"):
            with self.subTest(token=repr(token)), self.assertRaises(ValueError):
                self.client.get_creator_goals("123", token)
        self.assertEqual(self.session.calls, [])

    def test_get_creator_goals_maps_authentication_and_permission_errors(self):
        for status, error in (
            (401, TwitchHelixAuthenticationError),
            (403, TwitchHelixAuthorizationError),
            (429, TwitchHelixRateLimitError),
            (503, TwitchHelixTransientError),
        ):
            with self.subTest(status=status):
                self.response.status_code = status
                with self.assertRaises(error):
                    self.client.get_creator_goals("123", "broadcaster-token")
                self.response.status_code = 200


class TwitchStreamMetadataValidationTests(TwitchHelixTests):
    def _stream(self, **overrides):
        item = {
            "user_id": "123", "id": "456", "started_at": "2026-12-28T12:00:00Z",
            "viewer_count": 10, "user_login": "someuser", "user_name": "Some User",
            "game_id": "", "game_name": "", "title": "Live", "language": "en",
            "type": "live", "tags": ["English"], "is_mature": False,
        }
        item.update(overrides)
        self.response.payload = {"data": [item]}
        return self.client.get_streams(user_ids=["123"])

    def test_stream_lookup_rejects_blank_names_and_category(self):
        for overrides in ({"user_name": "   "}, {"game_id": "509658", "game_name": "  "}):
            with self.subTest(overrides=overrides), self.assertRaises(TwitchHelixRequestError):
                self._stream(**overrides)
            self.assertTrue(self.response.closed)

    def test_stream_lookup_rejects_empty_and_duplicate_tags(self):
        for tags in ([""], ["  "], ["English", "English"]):
            with self.subTest(tags=tags), self.assertRaises(TwitchHelixRequestError):
                self._stream(tags=tags)
            self.assertTrue(self.response.closed)

    def test_stream_lookup_disables_http_redirects(self):
        self._stream()
        self.assertFalse(self.session.calls[-1][2]["allow_redirects"])
        self.assertTrue(self.response.closed)

    def test_stream_lookup_requires_live_stream_type(self):
        for stream_type in ("", "vod", "LIVE"):
            with self.subTest(stream_type=stream_type), self.assertRaises(TwitchHelixRequestError):
                self._stream(type=stream_type)
            self.assertTrue(self.response.closed)

    def test_stream_lookup_rejects_invalid_timezone_offsets(self):
        for timestamp in ("2026-12-28T12:00:00+99:99", "2026-12-28T12:00:00"):
            with self.subTest(timestamp=timestamp), self.assertRaises(TwitchHelixRequestError):
                self._stream(started_at=timestamp)
            self.assertTrue(self.response.closed)


class TwitchStreamScheduleTests(TwitchHelixTests):
    def test_schedule_returns_sanitized_segments_and_cursor(self):
        self.response.payload={"data":{"broadcaster_id":"123","broadcaster_name":"SomeUser","vacation":{"is_vacation":False},"segments":[{"id":"s1","start_time":"2026-12-28T12:00:00Z","end_time":"2026-12-28T13:00:00Z","title":"Live","is_recurring":False,"category":{"id":"509658","name":"Just Chatting"},"private":"discard"}]},"pagination":{"cursor":"next"}}
        result=self.client.get_stream_schedule("123","broadcaster-token")
        self.assertEqual(result["segments"][0]["category_name"],"Just Chatting")
        self.assertNotIn("private",result["segments"][0]);self.assertEqual(result["cursor"],"next")
        self.assertEqual(self.session.calls[0][0],"https://api.twitch.tv/helix/schedule");self.assertTrue(self.response.closed)

    def test_schedule_uses_cursor_as_after_parameter(self):
        self.response.payload={"data":{"broadcaster_id":"123","broadcaster_name":"SomeUser","segments":[]},"pagination":{"cursor":"next"}}
        self.client.get_stream_schedule("123","token","opaque_cursor-123")
        self.assertEqual(self.session.calls[0][1]["params"],[("broadcaster_id","123"),("after","opaque_cursor-123")])

    def test_schedule_rejects_invalid_cursor_before_request(self):
        for cursor in ("", "bad cursor", "x"*513, "line\\nbreak"):
            with self.subTest(cursor=cursor):
                with self.assertRaises(ValueError): self.client.get_stream_schedule("123","token",cursor)
        self.assertEqual(self.session.calls,[])

    def test_schedule_rejects_bad_broadcaster_and_segment(self):
        for data in ({"broadcaster_id":"999","broadcaster_name":"Other","segments":[]},
                     {"broadcaster_id":"123","broadcaster_name":"SomeUser","segments":[{"id":"s","start_time":"bad","end_time":"2026-12-28T13:00:00Z","title":"x"}]}):
            self.response=FakeResponse(payload={"data":data});self.session.response=self.response
            with self.assertRaises(TwitchHelixRequestError): self.client.get_stream_schedule("123","token")
            self.assertTrue(self.response.closed)

    def test_schedule_rejects_reversed_segment_and_vacation_windows(self):
        base = {
            "broadcaster_id": "123", "broadcaster_name": "SomeUser",
            "segments": [{
                "id": "s1", "start_time": "2026-12-28T13:00:00Z",
                "end_time": "2026-12-28T12:00:00Z", "title": "Live",
            }],
        }
        self.response.payload = {"data": base}
        with self.assertRaises(TwitchHelixRequestError):
            self.client.get_stream_schedule("123", "token")
        self.response.payload = {"data": {
            "broadcaster_id": "123", "broadcaster_name": "SomeUser",
            "vacation": {
                "is_vacation": True, "start_time": "2026-12-30T00:00:00Z",
                "end_time": "2026-12-29T00:00:00Z",
            }, "segments": [],
        }}
        with self.assertRaises(TwitchHelixRequestError):
            self.client.get_stream_schedule("123", "token")

    def test_schedule_rejects_partial_vacation_window_and_invalid_response_cursor(self):
        self.response.payload = {"data": {
            "broadcaster_id": "123", "broadcaster_name": "SomeUser",
            "vacation": {"is_vacation": True, "start_time": "2026-12-29T00:00:00Z"},
            "segments": [],
        }}
        with self.assertRaises(TwitchHelixRequestError):
            self.client.get_stream_schedule("123", "token")
        self.response.payload = {
            "data": {"broadcaster_id": "123", "broadcaster_name": "SomeUser", "segments": []},
            "pagination": {"cursor": "bad cursor"},
        }
        with self.assertRaises(TwitchHelixRequestError):
            self.client.get_stream_schedule("123", "token")

    def test_schedule_rejects_control_characters_in_broadcaster_token(self):
        for token in ("bad token", "bad\\ntoken", "bad\\x7ftoken"):
            with self.subTest(token=repr(token)), self.assertRaises(ValueError):
                self.client.get_stream_schedule("123", token)
        self.assertEqual(self.session.calls, [])

    def test_schedule_maps_missing_scope(self):
        self.response.status_code=403
        with self.assertRaises(TwitchHelixAuthorizationError): self.client.get_stream_schedule("123","token")


if __name__ == "__main__":
    unittest.main()

 
class TwitchChannelMetadataUniquenessTests(unittest.TestCase):
    def test_channel_info_rejects_empty_or_duplicate_tags(self):
        for tags in ([""], ["  "], ["Gaming", "Gaming"]):
            with self.subTest(tags=tags):
                self.session.response = FakeResponse(payload={"data": [{
                    "broadcaster_id": "123", "broadcaster_name": "SomeUser",
                    "tags": tags,
                }]})
                with self.assertRaises(TwitchHelixRequestError):
                    self.client.get_channel_info("123")
                self.assertTrue(self.session.response.closed)

    def test_channel_info_rejects_blank_classification_identity(self):
        for label in ({"id": "   ", "name": "Label"},
                      {"id": "Profanity", "name": "   "}):
            with self.subTest(label=label):
                self.session.response = FakeResponse(payload={"data": [{
                    "broadcaster_id": "123", "broadcaster_name": "SomeUser",
                    "content_classification_labels": [label],
                }]})
                with self.assertRaises(TwitchHelixRequestError):
                    self.client.get_channel_info("123")
                self.assertTrue(self.session.response.closed)


class TwitchChannelMetadataControlCharacterTests(unittest.TestCase):
    def test_channel_info_rejects_control_and_unpaired_surrogate_metadata(self):
        base = {"broadcaster_id": "123", "broadcaster_name": "SomeUser"}
        invalid_cases = (
            {"tags": ["bad\ntag"]},
            {"tags": ["bad\ud800tag"]},
            {"content_classification_labels": ["bad\x7flabel"]},
            {"content_classification_labels": ["bad\udffflabel"]},
        )
        for metadata in invalid_cases:
            with self.subTest(metadata=metadata):
                self.session.response = FakeResponse(payload={"data": [{**base, **metadata}]})
                with self.assertRaises(TwitchHelixRequestError):
                    self.client.get_channel_info("123")
                self.assertTrue(self.session.response.closed)

    def test_channel_info_rejects_whitespace_only_identity_and_category_names(self):
        from twitch_helix import TwitchChannelInfo
        common = dict(
            broadcaster_id="123", broadcaster_name="SomeUser",
            broadcaster_language="", game_id="", game_name="", title="",
            delay=0, tags=(), content_classification_labels=(), is_branded_content=False,
        )
        for field, value in (("broadcaster_name", "  \\t "),
                             ("game_id", "509658"), ("game_name", "   ")):
            with self.subTest(field=field, value=repr(value)):
                with self.assertRaises(ValueError):
                    TwitchChannelInfo(**{**common, field: value})

    def test_get_channel_info_rejects_whitespace_only_broadcaster_name(self):
        self.session.response = FakeResponse(payload={"data": [{
            "broadcaster_id": "123", "broadcaster_name": "   ",
        }]})
        with self.assertRaises(TwitchHelixRequestError):
            self.client.get_channel_info("123")
        self.assertTrue(self.session.response.closed)

    def test_channel_info_dataclass_requires_canonical_broadcaster_identity(self):
        from twitch_helix import TwitchChannelInfo
        common = dict(
            broadcaster_id="123", broadcaster_name="SomeUser",
            broadcaster_language="", game_id="", game_name="", title="",
            delay=0, tags=(), content_classification_labels=(), is_branded_content=False,
        )
        for field, value in (("broadcaster_id", "not-numeric"),
                             ("broadcaster_id", "9" * 33),
                             ("broadcaster_name", "")):
            with self.subTest(field=field, value=value):
                with self.assertRaises(ValueError):
                    TwitchChannelInfo(**{**common, field: value})

    def test_get_channel_info_rejects_unpaired_surrogate_in_classification_name(self):
        self.session.response = FakeResponse(payload={"data": [{
            "broadcaster_id": "123", "broadcaster_name": "SomeUser",
            "content_classification_labels": [{"id": "Profanity", "name": "Bad\\ud800Name"}],
        }]})
        with self.assertRaises(TwitchHelixRequestError):
            self.client.get_channel_info("123")
        self.assertTrue(self.session.response.closed)

    def test_channel_info_dataclass_rejects_control_characters_in_metadata(self):
        from twitch_helix import TwitchChannelInfo
        common = dict(
            broadcaster_id="123", broadcaster_name="SomeUser",
            broadcaster_language="", game_id="", game_name="", title="",
            delay=0, content_classification_labels=(), is_branded_content=False,
        )
        for field, value in (("tags", ("bad\ntag",)), ("tags", ("bad\ud800tag",)),
                             ("content_classification_labels", ("bad\x7flabel",))):
            with self.subTest(field=field, value=repr(value)):
                with self.assertRaises(ValueError):
                    TwitchChannelInfo(**{**common, "tags": (), field: value})


class TwitchUserProfileIdentityValidationTests(unittest.TestCase):
    def test_profile_model_rejects_malformed_twitch_identity(self):
        from twitch_helix import TwitchUserProfile
        common = dict(
            user_id="123", login="some_user", display_name="Some User",
            broadcaster_type="", description="", profile_image_url="",
            offline_image_url="", created_at="",
        )
        invalid = (
            {"user_id": "not-numeric"},
            {"user_id": "1" * 33},
            {"login": "invalid login"},
            {"login": "x" * 26},
            {"login": "bad-login"},
            {"login": ""},
        )
        for changes in invalid:
            with self.subTest(changes=changes):
                with self.assertRaises(ValueError):
                    TwitchUserProfile(**{**common, **changes})

    def test_profile_parser_rejects_malformed_identity_and_closes_response(self):
        for record in (
            {"id": "abc", "login": "someuser", "display_name": "Some User"},
            {"id": "123", "login": "bad login", "display_name": "Some User"},
            {"id": "123", "login": "x" * 26, "display_name": "Some User"},
        ):
            with self.subTest(record=record):
                self.session.response = FakeResponse(payload={"data": [record]})
                with self.assertRaises(TwitchHelixRequestError):
                    self.client.get_user_profiles(logins=["someuser"])
                self.assertTrue(self.session.response.closed)


class TwitchUserIdentityParserValidationTests(unittest.TestCase):
    def test_user_lookup_rejects_malformed_twitch_identity(self):
        for record in (
            {"id": "abc", "login": "someuser", "display_name": "Some User"},
            {"id": "1" * 33, "login": "someuser", "display_name": "Some User"},
            {"id": "123", "login": "bad login", "display_name": "Some User"},
            {"id": "123", "login": "x" * 26, "display_name": "Some User"},
        ):
            with self.subTest(record=record):
                self.session.response = FakeResponse(payload={"data": [record]})
                with self.assertRaises(TwitchHelixRequestError):
                    self.client.get_users(logins=["someuser"])
                self.assertTrue(self.session.response.closed)
 
    def test_create_custom_reward_posts_validated_payload_and_checks_identity(self):
        self.response.payload = {"data": [{
            "id": "reward-new", "broadcaster_id": "123", "title": "Community choice",
            "cost": 500, "is_enabled": True,
        }]}
        result = self.client.create_custom_reward(
            "123", "broadcaster-token", {"title": "Community choice", "cost": 500})
        self.assertEqual(result, {
            "id": "reward-new", "broadcaster_id": "123", "title": "Community choice",
            "cost": 500, "is_enabled": True,
        })
        method, url, kwargs = self.session.calls[0]
        self.assertEqual(method, "POST")
        self.assertEqual(url, "https://api.twitch.tv/helix/channel_points/custom_rewards")
        self.assertEqual(kwargs["params"], [("broadcaster_id", "123")])
        self.assertEqual(kwargs["json"], {"title": "Community choice", "cost": 500})
        self.assertTrue(self.response.closed)

    def test_create_custom_reward_rejects_invalid_input_before_request(self):
        for broadcaster, token, reward in (
            ("abc", "token", {"title": "Valid", "cost": 10}),
            ("123", "", {"title": "Valid", "cost": 10}),
            ("123", "token", {"title": "", "cost": 10}),
            ("123", "token", {"title": "x" * 46, "cost": 10}),
            ("123", "token", {"title": "Valid", "cost": True}),
            ("123", "token", {"title": "Valid", "cost": 10, "is_enabled": 1}),
            ("123", "token", {"title": "Valid", "cost": 10, "unexpected": True}),
        ):
            with self.subTest(reward=reward):
                with self.assertRaises(ValueError):
                    self.client.create_custom_reward(broadcaster, token, reward)
        self.assertEqual(self.session.calls, [])


    def test_create_custom_reward_rejects_malformed_optional_fields_before_request(self):
        invalid_rewards = (
            {"title": "Valid", "cost": 10, "prompt": "bad\ntext"},
            {"title": "Valid", "cost": 10, "prompt": "x" * 201},
            {"title": "Valid", "cost": 10, "background_color": "red"},
            {"title": "Valid", "cost": 10, "is_user_input_required": 1},
            {"title": "Valid", "cost": 10, "is_max_per_stream_enabled": "true"},
            {"title": "Valid", "cost": 10, "max_per_stream": True},
            {"title": "Valid", "cost": 10, "global_cooldown_seconds": -1},
        )
        for reward in invalid_rewards:
            with self.subTest(reward=reward), self.assertRaises(ValueError):
                self.client.create_custom_reward("123", "token", reward)
        self.assertEqual(self.session.calls, [])

    def test_create_custom_reward_timeout_statuses_are_ambiguous(self):
        for status in (408, 425):
            with self.subTest(status=status):
                self.response = FakeResponse(status=status)
                self.session.response = self.response
                with self.assertRaises(TwitchHelixMutationUnknownError):
                    self.client.create_custom_reward(
                        "123", "token", {"title": "New", "cost": 10},
                    )
                self.assertTrue(self.response.closed)
                self.assertEqual(len(self.session.calls), 1)
                self.session.calls.clear()

    def test_create_custom_reward_does_not_retry_ambiguous_server_outcome(self):
        self.response.status_code = 503
        with self.assertRaises(TwitchHelixMutationUnknownError):
            self.client.create_custom_reward("123", "token", {"title": "New", "cost": 10})
        self.assertTrue(self.response.closed)
        self.assertEqual(len(self.session.calls), 1)

    def test_update_custom_reward_sends_validated_patch_and_returns_minimal_result(self):
        self.response.payload = {"data": [{
            "id": "reward-1", "broadcaster_id": "123", "title": "New title",
            "cost": 250,
        }]}
        result = self.client.update_custom_reward(
            "123", "reward-1", "broadcaster-token", {"title": "New title", "cost": 250})
        self.assertEqual(result, {
            "id": "reward-1", "broadcaster_id": "123", "title": "New title", "cost": 250,
        })
        method, url, kwargs = self.session.calls[0]
        self.assertEqual(method, "PATCH")
        self.assertEqual(url, "https://api.twitch.tv/helix/channel_points/custom_rewards")
        self.assertEqual(kwargs["json"], {"title": "New title", "cost": 250})
        self.assertTrue(self.response.closed)

    def test_update_custom_reward_rejects_invalid_fields_before_request(self):
        for updates in ({}, {"title": "x" * 46}, {"cost": True}, {"is_enabled": 1},
                        {"unknown": "value"}, {"background_color": "purple"}):
            with self.subTest(updates=updates):
                with self.assertRaises(ValueError):
                    self.client.update_custom_reward("123", "reward-1", "token", updates)
        self.assertEqual(self.session.calls, [])

    def test_delete_custom_reward_uses_exact_identity_and_no_body(self):
        self.response.status_code = 204
        result = self.client.delete_custom_reward("123", "reward-1", "broadcaster-token")
        self.assertEqual(result, {"id": "reward-1", "broadcaster_id": "123", "deleted": "true"})
        method, url, kwargs = self.session.calls[0]
        self.assertEqual(method, "DELETE")
        self.assertEqual(url, "https://api.twitch.tv/helix/channel_points/custom_rewards")
        self.assertEqual(kwargs["params"], [("broadcaster_id", "123"), ("id", "reward-1")])
        self.assertNotIn("json", kwargs)
        self.assertTrue(self.response.closed)

    def test_delete_custom_reward_rejects_invalid_identity_before_request(self):
        for args in (("abc", "reward-1", "token"), ("123", "", "token"),
                     ("123", "reward-1", ""), ("123", "x" * 129, "token")):
            with self.subTest(args=args), self.assertRaises(ValueError):
                self.client.delete_custom_reward(*args)
        self.assertEqual(self.session.calls, [])

    def test_delete_custom_reward_classifies_authorization_and_rate_limit_responses(self):
        for status, error in (
            (401, TwitchHelixAuthenticationError),
            (403, TwitchHelixAuthorizationError),
            (429, TwitchHelixRateLimitError),
            (404, TwitchHelixRequestError),
        ):
            with self.subTest(status=status):
                self.session.response = FakeResponse(status=status)
                with self.assertRaises(error):
                    self.client.delete_custom_reward("123", "reward-1", "token")
                self.assertTrue(self.session.response.closed)
        self.assertEqual(len(self.session.calls), 4)

    def test_delete_custom_reward_does_not_retry_ambiguous_server_outcome(self):
        self.response.status_code = 503
        with self.assertRaises(TwitchHelixMutationUnknownError):
            self.client.delete_custom_reward("123", "reward-1", "token")
        self.assertTrue(self.response.closed)
        self.assertEqual(len(self.session.calls), 1)

    def test_update_custom_reward_redemption_fulfills_or_cancels_exact_redemption(self):
        self.response.payload = {"data": [{
            "id": "redemption-1", "broadcaster_id": "123", "status": "FULFILLED",
            "reward": {"id": "reward-1"},
        }]}
        result = self.client.update_custom_reward_redemption(
            "123", "reward-1", "redemption-1", "FULFILLED", "broadcaster-token")
        self.assertEqual(result, {
            "id": "redemption-1", "reward_id": "reward-1",
            "broadcaster_id": "123", "status": "FULFILLED",
        })
        method, url, kwargs = self.session.calls[0]
        self.assertEqual(method, "PATCH")
        self.assertEqual(url, "https://api.twitch.tv/helix/channel_points/custom_rewards/redemptions")
        self.assertEqual(kwargs["params"], [
            ("broadcaster_id", "123"), ("reward_id", "reward-1"), ("id", "redemption-1")])
        self.assertEqual(kwargs["json"], {"status": "FULFILLED"})
        self.assertTrue(self.response.closed)

    def test_update_custom_reward_redemption_rejects_invalid_status_and_identity(self):
        for args in (
            ("abc", "reward-1", "redemption-1", "FULFILLED", "token"),
            ("123", "reward-1", "redemption-1", "PENDING", "token"),
            ("123", "reward-1", "redemption-1", [], "token"),
            ("123", "reward-1", "redemption-1", "CANCELED", ""),
        ):
            with self.subTest(args=args):
                with self.assertRaises(ValueError):
                    self.client.update_custom_reward_redemption(*args)
        self.assertEqual(self.session.calls, [])

    def test_reward_mutations_do_not_retry_ambiguous_server_outcomes(self):
        self.response.status_code = 503
        with self.assertRaises(TwitchHelixMutationUnknownError):
            self.client.update_custom_reward("123", "reward-1", "token", {"title": "Updated"})
        self.assertTrue(self.response.closed)
        self.response.status_code = 503
        with self.assertRaises(TwitchHelixMutationUnknownError):
            self.client.update_custom_reward_redemption(
                "123", "reward-1", "redemption-1", "CANCELED", "token")
        self.assertTrue(self.response.closed)
        self.response.status_code = 200

