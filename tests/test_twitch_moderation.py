import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from twitch_credentials import save_twitch_credentials
from twitch_moderation import TwitchModerationClient, MODERATION_SCOPE
from provider_contracts import DeliveryResult
from twitch_user_oauth import TwitchUserOAuthTransientError


class FakeResponse:
    def __init__(self, status_code, payload=None, chunks=None):
        import json
        self.status_code = status_code
        self.payload = payload
        self.content = json.dumps(payload).encode("utf-8") if payload is not None else b""
        self.chunks = chunks
        self.closed = False

    def iter_content(self, chunk_size):
        if self.chunks is not None:
            yield from self.chunks
        else:
            for offset in range(0, len(self.content), chunk_size):
                yield self.content[offset:offset + chunk_size]

    def json(self):
        return self.payload

    def close(self):
        self.closed = True


class TwitchModerationClientTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        save_twitch_credentials(self.root, {"client_id": "client-id", "client_secret": "secret"})
        self.oauth = Mock()
        self.oauth.store.status.return_value = {
            "connected": True, "user_id": "2002", "scopes": [MODERATION_SCOPE]
        }
        self.oauth.get_valid_access_token.return_value = "access-token"
        self.session = Mock()

    def make_client(self):
        return TwitchModerationClient(self.root, "1001", self.oauth, session=self.session)


    def test_non_moderator_delay_requires_an_integer_duration(self):
        self.oauth.store.status.return_value.update(
            scopes=["moderator:manage:chat_settings"]
        )
        client = self.make_client()
        for duration in (2.0, 4.0, 6.0, True, False, "2", None):
            with self.subTest(duration=duration):
                result = client.set_chat_mode("non_moderator_delay", True, duration)
                self.assertEqual(result.status, "rejected")
        self.session.patch.assert_not_called()

    def test_non_moderator_delay_accepts_only_supported_integer_durations(self):
        self.oauth.store.status.return_value.update(
            scopes=["moderator:manage:chat_settings"]
        )
        self.session.patch.return_value = FakeResponse(204)
        client = self.make_client()
        for duration in (2, 4, 6):
            with self.subTest(duration=duration):
                self.session.patch.reset_mock()
                result = client.set_chat_mode("non_moderator_delay", True, duration)
                self.assertEqual(result.status, "sent")
                self.assertEqual(
                    self.session.patch.call_args.kwargs["json"],
                    {"non_moderator_chat_delay": True,
                     "non_moderator_chat_delay_duration": duration},
                )

    def test_set_chat_color_uses_connected_user_scope_and_put(self):
        self.oauth.store.status.return_value.update(scopes=["user:manage:chat_color"])
        self.session.put.return_value = FakeResponse(204)
        result = self.make_client().set_chat_color("blue_violet")
        self.assertEqual(result.status, "sent")
        args, kwargs = self.session.put.call_args
        self.assertEqual(args[0], "https://api.twitch.tv/helix/chat/color")
        self.assertEqual(kwargs["params"], {"user_id": "2002", "color": "blue_violet"})
        self.assertEqual(kwargs["headers"]["Authorization"], "Bearer access-token")
        self.assertFalse(kwargs["allow_redirects"])
        self.assertTrue(self.session.put.return_value.closed)

    def test_set_chat_color_fails_closed_for_scope_and_invalid_color(self):
        client = self.make_client()
        self.assertEqual(client.set_chat_color("not-a-twitch-color").status, "rejected")
        self.assertEqual(self.session.put.call_count, 0)
        self.oauth.store.status.return_value.update(scopes=[])
        self.assertEqual(client.set_chat_color("blue").status, "permanent_failure")
        self.assertEqual(self.session.put.call_count, 0)

    def test_set_chat_color_marks_server_failure_as_unknown(self):
        self.oauth.store.status.return_value.update(scopes=["user:manage:chat_color"])
        self.session.put.return_value = FakeResponse(500)
        result = self.make_client().set_chat_color("green")
        self.assertEqual(result.status, "unknown")
        self.assertTrue(self.session.put.return_value.closed)

    def test_create_raid_uses_broadcaster_scope_and_target(self):
        self.oauth.store.status.return_value.update(
            user_id="1001", scopes=["channel:manage:raids"],
        )
        self.session.post.return_value = FakeResponse(200, {"data": [{
            "created_at": "2026-12-27T12:00:00Z", "is_mature": False
        }]})
        result = self.make_client().create_raid("3003")
        self.assertEqual(result.status, "sent")
        args, kwargs = self.session.post.call_args
        self.assertEqual(args[0], "https://api.twitch.tv/helix/raids")
        self.assertEqual(kwargs["params"], {
            "from_broadcaster_id": "1001", "to_broadcaster_id": "3003",
        })
        self.assertEqual(kwargs["headers"]["Authorization"], "Bearer access-token")
        self.assertTrue(kwargs["stream"])
        self.assertTrue(self.session.post.return_value.closed)

    def test_create_raid_requires_a_well_formed_bounded_success_acknowledgement(self):
        self.oauth.store.status.return_value.update(user_id="1001", scopes=["channel:manage:raids"])
        malformed = (
            None, {}, {"data": []}, {"data": [{ "created_at": "now", "is_mature": 1 }]},
            {"data": [{"created_at": "", "is_mature": False}]},
            {"data": [{"created_at": "x" * 65, "is_mature": False}]},
            {"data": [{ "created_at": "now", "is_mature": False }, {"created_at": "later", "is_mature": True}]},
        )
        for payload in malformed:
            with self.subTest(payload=payload):
                response = FakeResponse(200, payload)
                self.session.post.return_value = response
                result = self.make_client().create_raid("3003")
                self.assertEqual(result.status, "unknown")
                self.assertTrue(response.closed)

    def test_create_raid_accepts_valid_success_acknowledgement(self):
        self.oauth.store.status.return_value.update(user_id="1001", scopes=["channel:manage:raids"])
        response = FakeResponse(200, {"data": [{"created_at": "2026-12-27T12:00:00Z", "is_mature": False}]})
        self.session.post.return_value = response
        self.assertEqual(self.make_client().create_raid("3003").status, "sent")
        self.assertTrue(response.closed)

    def test_create_raid_fails_closed_for_missing_scope_or_invalid_target(self):
        self.oauth.store.status.return_value.update(user_id="1001", scopes=[])
        self.assertEqual(self.make_client().create_raid("3003").status, "permanent_failure")
        self.assertEqual(self.make_client().create_raid("not-an-id").status, "rejected")
        self.session.post.assert_not_called()

    def test_create_raid_rejects_self_raid_and_preserves_ambiguous_outcome(self):
        self.oauth.store.status.return_value.update(user_id="1001", scopes=["channel:manage:raids"])
        self.assertEqual(self.make_client().create_raid("1001").status, "rejected")
        self.session.post.assert_not_called()
        import requests
        self.session.post.side_effect = requests.Timeout()
        self.assertEqual(self.make_client().create_raid("3003").status, "unknown")

    def test_cancel_raid_uses_broadcaster_identity_and_scope(self):
        self.oauth.store.status.return_value.update(user_id="1001", scopes=["channel:manage:raids"])
        self.session.delete.return_value = FakeResponse(204)
        result = self.make_client().cancel_raid()
        self.assertEqual(result.status, "sent")
        self.assertEqual(self.session.delete.call_args.args[0], "https://api.twitch.tv/helix/raids")
        self.assertEqual(self.session.delete.call_args.kwargs["params"], {"broadcaster_id": "1001"})
        self.assertTrue(self.session.delete.return_value.closed)

    def test_cancel_raid_requires_empty_204_acknowledgement_body(self):
        self.oauth.store.status.return_value.update(user_id="1001", scopes=["channel:manage:raids"])
        response = FakeResponse(204, chunks=[b"unexpected"])
        self.session.delete.return_value = response
        self.assertEqual(self.make_client().cancel_raid().status, "unknown")
        self.assertTrue(response.closed)

        response = FakeResponse(204, chunks=[])
        self.session.delete.return_value = response
        self.assertEqual(self.make_client().cancel_raid().status, "sent")
        self.assertTrue(response.closed)

    def test_cancel_raid_rejects_wrong_identity_scope_and_missing_pending_raid(self):
        self.oauth.store.status.return_value.update(user_id="2002", scopes=["channel:manage:raids"])
        self.assertEqual(self.make_client().cancel_raid().status, "permanent_failure")
        self.oauth.store.status.return_value.update(user_id="1001", scopes=[])
        self.assertEqual(self.make_client().cancel_raid().status, "permanent_failure")
        self.session.delete.assert_not_called()
        self.oauth.store.status.return_value.update(user_id="1001", scopes=["channel:manage:raids"])
        self.session.delete.return_value = FakeResponse(404)
        self.assertEqual(self.make_client().cancel_raid().status, "rejected")

    def test_cancel_raid_preserves_ambiguous_transport_outcomes(self):
        import requests
        self.oauth.store.status.return_value.update(user_id="1001", scopes=["channel:manage:raids"])
        self.session.delete.side_effect = requests.Timeout()
        self.assertEqual(self.make_client().cancel_raid().status, "unknown")


    def test_timeout_rejects_control_characters_in_reason_before_transport(self):
        client = self.make_client()
        for reason in ("bad\\nreason", "bad\\rreason", "bad\\x00reason", "bad\\x7freason", "x" * 501):
            with self.subTest(reason=repr(reason)):
                self.assertEqual(client.timeout_user("3003", 300, reason).status, "rejected")
        self.session.post.assert_not_called()

    def test_transient_oauth_refresh_is_retryable_before_moderation_dispatch(self):
        self.oauth.get_valid_access_token.side_effect = TwitchUserOAuthTransientError(
            "sanitized temporary OAuth outage"
        )
        result = self.make_client().timeout_user("3003", 60, "reason")
        self.assertEqual(result.status, "retryable_failure")
        self.assertIn("temporarily unavailable", result.detail)
        self.session.post.assert_not_called()

    def test_timeout_accepts_plain_text_reason(self):
        self.session.post.return_value = FakeResponse(200, {"data": [{
            "broadcaster_id": "1001", "moderator_id": "2002", "user_id": "3003"
        }]})
        result = self.make_client().timeout_user("3003", 300, "Please follow chat rules")
        self.assertEqual(result.status, "sent")
        self.assertEqual(self.session.post.call_args.kwargs["json"]["data"]["reason"],
                         "Please follow chat rules")

    def test_timeout_requires_matching_success_acknowledgement(self):
        self.session.post.return_value = FakeResponse(200, {"data": [{
            "broadcaster_id": "1001", "moderator_id": "2002", "user_id": "3003"
        }]})
        result = self.make_client().timeout_user("3003", 300, "rule")
        self.assertEqual(result.status, "sent")
        kwargs = self.session.post.call_args.kwargs
        self.assertEqual(kwargs["json"]["data"], {"user_id": "3003", "duration": 300, "reason": "rule"})
        self.assertIn("moderator_id=2002", self.session.post.call_args.args[0])
        self.assertTrue(self.session.post.call_args.kwargs["stream"])
        self.assertTrue(self.session.post.return_value.closed)

    def test_missing_scope_and_invalid_duration_fail_closed(self):
        self.oauth.store.status.return_value["scopes"] = []
        self.assertEqual(self.make_client().timeout_user("3003", 60).status, "permanent_failure")
        self.assertEqual(self.make_client().timeout_user("3003", 0).status, "rejected")
        self.session.post.assert_not_called()

    def test_unverified_acknowledgement_is_unknown(self):
        self.session.post.return_value = FakeResponse(200, {"data": [{
            "broadcaster_id": "other", "moderator_id": "2002", "user_id": "3003"
        }]})
        self.assertEqual(self.make_client().timeout_user("3003", 60).status, "unknown")

    def test_timeout_network_ambiguity_is_not_reported_as_success(self):
        import requests
        self.session.post.side_effect = requests.Timeout()
        self.assertEqual(self.make_client().timeout_user("3003", 60).status, "unknown")

    def test_oversized_timeout_acknowledgement_is_unknown_without_json_parsing(self):
        response = FakeResponse(200, {"data": [{
            "broadcaster_id": "1001", "moderator_id": "2002", "user_id": "3003"
        }]})
        response.content = b"x" * (16 * 1024 + 1)
        response.json = Mock(side_effect=AssertionError("oversized body must not be parsed"))
        self.session.post.return_value = response
        self.assertEqual(self.make_client().timeout_user("3003", 60).status, "unknown")


class TwitchPermanentBanTransportTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        save_twitch_credentials(self.root, {"client_id": "client-id", "client_secret": "secret"})
        self.oauth = Mock()
        self.oauth.store.status.return_value = {
            "connected": True, "user_id": "2002", "scopes": [MODERATION_SCOPE]
        }
        self.oauth.get_valid_access_token.return_value = "access-token"
        self.session = Mock()
        self.client = TwitchModerationClient(self.root, "1001", self.oauth, session=self.session)

    def test_permanent_ban_verifies_full_response_identity(self):
        self.session.post.return_value = FakeResponse(200, {"data": [{
            "broadcaster_id": "1001", "moderator_id": "2002", "user_id": "3003"
        }]})
        result = self.client.ban_user("3003", "Repeated harassment")
        self.assertEqual(result.status, "sent")
        self.assertEqual(self.session.post.call_args.kwargs["json"],
                         {"data": {"user_id": "3003", "reason": "Repeated harassment"}})
        self.assertIn("moderator_id=2002", self.session.post.call_args.args[0])

    def test_unban_requires_no_content_success(self):
        self.session.delete.return_value = FakeResponse(204)
        result = self.client.unban_user("3003")
        self.assertEqual(result.status, "sent")
        self.assertIn("user_id=3003", self.session.delete.call_args.args[0])
        self.assertIn("moderator_id=2002", self.session.delete.call_args.args[0])

    def test_unban_204_with_unexpected_body_is_unknown_and_closed(self):
        response = FakeResponse(204, chunks=[b"unexpected"])
        self.session.delete.return_value = response
        self.assertEqual(self.client.unban_user("3003").status, "unknown")
        self.assertTrue(response.closed)

    def test_unban_interrupted_acknowledgement_stream_returns_unknown(self):
        import requests

        class InterruptedResponse(FakeResponse):
            def iter_content(self, chunk_size):
                raise requests.ConnectionError("response stream interrupted")
                yield b""

        response = InterruptedResponse(204)
        self.session.delete.return_value = response
        result = self.client.unban_user("3003")
        self.assertEqual(result.status, "unknown")
        self.assertTrue(response.closed)

    def test_unban_unexpected_success_body_is_not_accepted(self):
        self.session.delete.return_value = FakeResponse(200, {"data": []})
        self.assertEqual(self.client.unban_user("3003").status, "permanent_failure")

    def test_permanent_ban_timeout_is_ambiguous(self):
        import requests
        self.session.post.side_effect = requests.Timeout()
        self.assertEqual(self.client.ban_user("3003").status, "unknown")

    def test_oversized_ban_acknowledgement_is_unknown_without_json_parsing(self):
        response = FakeResponse(200, {"data": [{
            "broadcaster_id": "1001", "moderator_id": "2002", "user_id": "3003"
        }]})
        response.content = b"x" * (16 * 1024 + 1)
        response.json = Mock(side_effect=AssertionError("oversized body must not be parsed"))
        self.session.post.return_value = response
        self.assertEqual(self.client.ban_user("3003").status, "unknown")

    def test_deeply_nested_ban_acknowledgement_returns_unknown(self):
        response = FakeResponse(200)
        response.content = b'{"data":' + b'[' * 1500 + b'0' + b']' * 1500 + b'}'
        self.session.post.return_value = response
        result = self.client.ban_user("3003")
        self.assertEqual(result.status, "unknown")
        self.assertTrue(response.closed)


    def test_unban_response_cleanup_failure_does_not_mask_confirmed_result(self):
        class CloseFailureResponse(FakeResponse):
            def close(self):
                raise OSError("close failed")
        self.session.delete.return_value = CloseFailureResponse(204)
        result = self.client.unban_user("3003")
        self.assertEqual(result.status, "sent")

    def test_unban_response_cleanup_failure_does_not_mask_http_rejection(self):
        class CloseFailureResponse(FakeResponse):
            def close(self):
                raise OSError("close failed")
        self.session.delete.return_value = CloseFailureResponse(403)
        result = self.client.unban_user("3003")
        self.assertEqual(result.status, "permanent_failure")


    def test_unban_timeout_is_unknown_and_never_automatically_retried(self):
        import requests
        self.session.delete.side_effect = requests.Timeout("response timed out")
        result = self.client.unban_user("3003")
        self.assertEqual(result.status, "unknown")
        self.session.delete.assert_called_once()
        self.assertTrue(self.session.delete.call_args.kwargs["stream"])

    def test_unban_connection_failure_is_unknown(self):
        import requests
        self.session.delete.side_effect = requests.ConnectionError("connection lost")
        result = self.client.unban_user("3003")
        self.assertEqual(result.status, "unknown")
        self.session.delete.assert_called_once()

    def test_unban_rejects_malformed_target_before_network_request(self):
        for target in ("", "abc", "１２３", "3" * 33):
            with self.subTest(target=target):
                result = self.client.unban_user(target)
                self.assertEqual(result.status, "rejected")
        self.session.delete.assert_not_called()

    def test_unban_rate_limit_is_retryable_but_not_retried_internally(self):
        self.session.delete.return_value = FakeResponse(429)
        result = self.client.unban_user("3003")
        self.assertEqual(result.status, "retryable_failure")
        self.session.delete.assert_called_once()


class TwitchModerationStreamingBoundsTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        save_twitch_credentials(self.root, {"client_id": "client-id", "client_secret": "secret"})
        self.oauth = Mock()
        self.oauth.store.status.return_value = {
            "connected": True, "user_id": "2002", "scopes": [MODERATION_SCOPE]
        }
        self.oauth.get_valid_access_token.return_value = "access-token"
        self.session = Mock()
        self.client = TwitchModerationClient(self.root, "1001", self.oauth, session=self.session)

    def test_split_oversized_acknowledgement_stops_at_limit_plus_one_and_closes(self):
        chunks = [b"x" * 4096 for _ in range(5)]
        response = FakeResponse(200, chunks=chunks)
        self.session.post.return_value = response
        result = self.client.timeout_user("3003", 60)
        self.assertEqual(result.status, "unknown")
        self.assertTrue(response.closed)
        self.assertTrue(self.session.post.call_args.kwargs["stream"])

    def test_interrupted_acknowledgement_stream_is_unknown_and_closed(self):
        import requests
        def interrupted():
            yield b'{"data":'
            raise requests.ConnectionError("connection lost")
        response = FakeResponse(200, chunks=interrupted())
        self.session.post.return_value = response
        self.assertEqual(self.client.ban_user("3003").status, "unknown")
        self.assertTrue(response.closed)

    def test_non_success_response_is_closed_without_consuming_body(self):
        response = FakeResponse(403, chunks=iter([b"must not be read"]))
        self.session.post.return_value = response
        self.assertEqual(self.client.timeout_user("3003", 60).status, "permanent_failure")
        self.assertTrue(response.closed)

    def test_valid_ban_acknowledgement_is_streamed_and_closed(self):
        response = FakeResponse(200, {"data": [{
            "broadcaster_id": "1001", "moderator_id": "2002", "user_id": "3003"
        }]})
        self.session.post.return_value = response
        self.assertEqual(self.client.ban_user("3003").status, "sent")
        self.assertTrue(response.closed)
        self.assertTrue(self.session.post.call_args.kwargs["stream"])

    def test_unban_non_success_response_is_closed(self):
        response = FakeResponse(403)
        self.session.delete.return_value = response
        self.assertEqual(self.client.unban_user("3003").status, "permanent_failure")
        self.assertTrue(response.closed)


class TwitchModerationAmbiguousServerFailureTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        save_twitch_credentials(self.root, {"client_id": "client-id", "client_secret": "secret"})
        self.oauth = Mock()
        self.oauth.store.status.return_value = {
            "connected": True, "user_id": "2002", "scopes": [MODERATION_SCOPE]
        }
        self.oauth.get_valid_access_token.return_value = "access-token"
        self.session = Mock()
        self.client = TwitchModerationClient(self.root, "1001", self.oauth, session=self.session)

    def test_timeout_server_error_is_unknown_not_retryable(self):
        self.session.post.return_value = FakeResponse(503)
        self.assertEqual(self.client.timeout_user("3003", 60).status, "unknown")

    def test_permanent_ban_server_error_is_unknown_not_retryable(self):
        self.session.post.return_value = FakeResponse(503)
        self.assertEqual(self.client.ban_user("3003").status, "unknown")

    def test_unban_server_error_is_unknown_not_retryable(self):
        self.session.delete.return_value = FakeResponse(503)
        self.assertEqual(self.client.unban_user("3003").status, "unknown")

    def test_timeout_and_too_early_mutation_responses_are_unknown(self):
        for status in (408, 425):
            with self.subTest(status=status):
                self.session.post.return_value = FakeResponse(status)
                self.assertEqual(self.client.ban_user("3003").status, "unknown")
                self.session.post.reset_mock()
                self.session.delete.return_value = FakeResponse(status)
                self.assertEqual(self.client.unban_user("3003").status, "unknown")
                self.session.delete.reset_mock()

    def test_explicit_rate_limit_remains_retryable(self):
        self.session.post.return_value = FakeResponse(429)
        self.assertEqual(self.client.ban_user("3003").status, "retryable_failure")


class TwitchModerationIdentityValidationTests(unittest.TestCase):
    def test_constructor_rejects_non_numeric_broadcaster_id(self):
        with tempfile.TemporaryDirectory() as root:
            with self.assertRaises(ValueError):
                TwitchModerationClient(root, "broadcaster-name", Mock(), session=Mock())

    def test_constructor_rejects_zero_broadcaster_id(self):
        with tempfile.TemporaryDirectory() as root:
            for invalid_id in ("0", "000000"):
                with self.subTest(invalid_id=invalid_id):
                    with self.assertRaises(ValueError):
                        TwitchModerationClient(root, invalid_id, Mock(), session=Mock())

    def test_moderation_rejects_non_numeric_target_before_network_call(self):
        with tempfile.TemporaryDirectory() as root:
            session = Mock()
            oauth = Mock()
            client = TwitchModerationClient(root, "1001", oauth, session=session)
            for result in (client.timeout_user("target-name", 60),
                           client.ban_user("target-name"),
                           client.unban_user("target-name")):
                self.assertEqual(result.status, "rejected")
            session.post.assert_not_called()
            session.delete.assert_not_called()


class TwitchModerationAsciiIdentityTests(unittest.TestCase):
    def test_non_ascii_decimal_target_ids_are_rejected(self):
        with tempfile.TemporaryDirectory() as root:
            session = Mock()
            oauth = Mock()
            client = TwitchModerationClient(root, "1001", oauth, session=session)
            # Arabic-Indic digits are decimal characters, but are not Twitch ID syntax.
            for result in (client.timeout_user("٣٠٠٣", 60),
                           client.ban_user("٣٠٠٣"),
                           client.unban_user("٣٠٠٣")):
                self.assertEqual(result.status, "rejected")
            session.post.assert_not_called()
            session.delete.assert_not_called()

    def test_non_ascii_broadcaster_id_is_rejected(self):
        with tempfile.TemporaryDirectory() as root:
            with self.assertRaises(ValueError):
                TwitchModerationClient(root, "١٠٠١", Mock(), session=Mock())


class TwitchModerationGrantShapeTests(unittest.TestCase):
    def test_malformed_or_unscoped_grants_fail_closed(self):
        with tempfile.TemporaryDirectory() as root:
            for malformed in (None, [], {"connected": True, "scopes": "moderator:manage:banned_users", "user_id": "2002"},
                              {"connected": True, "scopes": ["moderator:manage:banned_users"], "user_id": "²002"},
                              {"connected": False, "scopes": ["moderator:manage:banned_users"], "user_id": "2002"}):
                oauth = Mock()
                oauth.store.status.return_value = malformed
                session = Mock()
                client = TwitchModerationClient(root, "1001", oauth, session=session)
                self.assertEqual(client.timeout_user("3003", 60).status, "permanent_failure")
                self.assertEqual(client.ban_user("3003").status, "permanent_failure")
                self.assertEqual(client.unban_user("3003").status, "permanent_failure")
                session.post.assert_not_called()
                session.delete.assert_not_called()

    def test_status_read_failure_fails_closed(self):
        with tempfile.TemporaryDirectory() as root:
            oauth = Mock()
            oauth.store.status.side_effect = OSError("credential store unavailable")
            client = TwitchModerationClient(root, "1001", oauth, session=Mock())
            self.assertEqual(client.timeout_user("3003", 60).status, "permanent_failure")



class TwitchModerationTokenAcquisitionTests(unittest.TestCase):
    def test_token_provider_exception_fails_closed_before_request(self):
        with tempfile.TemporaryDirectory() as root:
            save_twitch_credentials(root, {"client_id": "client-id", "client_secret": "secret"})
            for operation in ("timeout_user", "ban_user", "unban_user"):
                oauth = Mock()
                oauth.store.status.return_value = {
                    "connected": True, "user_id": "2002", "scopes": [MODERATION_SCOPE]
                }
                oauth.get_valid_access_token.side_effect = RuntimeError("refresh subsystem failed")
                session = Mock()
                client = TwitchModerationClient(root, "1001", oauth, session=session)
                if operation == "timeout_user":
                    result = client.timeout_user("3003", 60)
                elif operation == "ban_user":
                    result = client.ban_user("3003")
                else:
                    result = client.unban_user("3003")
                self.assertEqual(result.status, "permanent_failure")
                session.post.assert_not_called()
                session.delete.assert_not_called()

    def test_empty_or_non_string_token_fails_closed(self):
        with tempfile.TemporaryDirectory() as root:
            save_twitch_credentials(root, {"client_id": "client-id", "client_secret": "secret"})
            for invalid_token in ("", "   ", None, 123):
                oauth = Mock()
                oauth.store.status.return_value = {
                    "connected": True, "user_id": "2002", "scopes": [MODERATION_SCOPE]
                }
                oauth.get_valid_access_token.return_value = invalid_token
                session = Mock()
                client = TwitchModerationClient(root, "1001", oauth, session=session)
                self.assertEqual(client.ban_user("3003").status, "permanent_failure")
                session.post.assert_not_called()


class TwitchModerationGrantStoreFailureTests(unittest.TestCase):
    def test_unexpected_status_store_exception_fails_closed(self):
        with tempfile.TemporaryDirectory() as root:
            oauth = Mock()
            oauth.store.status.side_effect = RuntimeError("store plugin crashed")
            session = Mock()
            client = TwitchModerationClient(root, "1001", oauth, session=session)
            self.assertEqual(client.ban_user("3003").status, "permanent_failure")
            session.post.assert_not_called()



class TwitchModerationResponseCleanupTests(unittest.TestCase):
    def test_close_exception_does_not_mask_verified_success(self):
        with tempfile.TemporaryDirectory() as root:
            save_twitch_credentials(root, {"client_id": "client-id", "client_secret": "secret"})
            oauth = Mock()
            oauth.store.status.return_value = {
                "connected": True, "user_id": "2002", "scopes": [MODERATION_SCOPE]
            }
            oauth.get_valid_access_token.return_value = "access-token"
            response = FakeResponse(200, {"data": [{
                "broadcaster_id": "1001", "moderator_id": "2002", "user_id": "3003"
            }]})
            response.close = Mock(side_effect=RuntimeError("transport cleanup failed"))
            session = Mock()
            session.post.return_value = response
            client = TwitchModerationClient(root, "1001", oauth, session=session)
            self.assertEqual(client.timeout_user("3003", 60).status, "sent")
            response.close.assert_called_once()


class TwitchShoutoutTransportTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        save_twitch_credentials(self.root, {"client_id": "client-id", "client_secret": "secret"})
        self.oauth = Mock()
        self.oauth.store.status.return_value = {
            "connected": True, "user_id": "2002",
            "scopes": [MODERATION_SCOPE, "moderator:manage:shoutouts"],
        }
        self.oauth.get_valid_access_token.return_value = "access-token"
        self.session = Mock()
        self.client = TwitchModerationClient(self.root, "1001", self.oauth, session=self.session)

    def test_shoutout_requires_empty_204_acknowledgement(self):
        response = FakeResponse(204)
        self.session.post.return_value = response
        result = self.client.create_shoutout("3003")
        self.assertEqual(result.status, "sent")
        self.assertEqual(self.session.post.call_args.kwargs["params"], {
            "from_broadcaster_id": "1001",
            "to_broadcaster_id": "3003",
            "moderator_id": "2002",
        })
        self.assertTrue(response.closed)

        response = FakeResponse(204, chunks=[b"unexpected"])
        self.session.post.return_value = response
        self.assertEqual(self.client.create_shoutout("3003").status, "unknown")
        self.assertTrue(response.closed)

    def test_shoutout_missing_scope_or_self_target_fails_before_transport(self):
        self.oauth.store.status.return_value["scopes"] = [MODERATION_SCOPE]
        self.assertEqual(self.client.create_shoutout("3003").status, "permanent_failure")
        self.oauth.store.status.return_value["scopes"].append("moderator:manage:shoutouts")
        self.assertEqual(self.client.create_shoutout("1001").status, "rejected")
        self.session.post.assert_not_called()

    def test_shoutout_timeout_statuses_are_unknown_without_retry(self):
        for status in (408, 425):
            with self.subTest(status=status):
                response = FakeResponse(status)
                self.session.post.return_value = response
                result = self.client.create_shoutout("3003")
                self.assertEqual(result.status, "unknown")
                self.assertTrue(response.closed)

    def test_shoutout_transport_timeout_is_unknown_without_retry(self):
        import requests
        self.session.post.side_effect = requests.Timeout()
        result = self.client.create_shoutout("3003")
        self.assertEqual(result.status, "unknown")
        self.session.post.assert_called_once()


class TwitchChatMessageDeletionTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        save_twitch_credentials(self.root, {"client_id": "client-id", "client_secret": "secret"})
        self.oauth = Mock()
        self.oauth.store.status.return_value = {"connected": True, "user_id": "2002", "scopes": [MODERATION_SCOPE, "moderator:manage:chat_messages"]}
        self.oauth.get_valid_access_token.return_value = "access-token"
        self.session = Mock()
        self.client = TwitchModerationClient(self.root, "1001", self.oauth, session=self.session)

    def test_delete_requires_scope_and_confirmed_no_content_response(self):
        response = FakeResponse(204)
        self.session.delete.return_value = response
        result = self.client.delete_chat_message("3003")
        self.assertEqual(result.status, "sent")
        self.assertEqual(self.session.delete.call_args.kwargs["params"], {"broadcaster_id": "1001", "moderator_id": "2002", "message_id": "3003"})
        self.assertTrue(response.closed)

        response = FakeResponse(204, chunks=[b"unexpected"])
        self.session.delete.return_value = response
        self.assertEqual(self.client.delete_chat_message("3003").status, "unknown")
        self.assertTrue(response.closed)

    def test_delete_missing_scope_or_invalid_id_fails_before_transport(self):
        self.oauth.store.status.return_value["scopes"] = [MODERATION_SCOPE]
        self.assertEqual(self.client.delete_chat_message("3003").status, "permanent_failure")
        self.oauth.store.status.return_value["scopes"].append("moderator:manage:chat_messages")
        self.assertEqual(self.client.delete_chat_message("not-an-id").status, "rejected")
        self.session.delete.assert_not_called()

    def test_delete_timeout_is_unknown_without_retry(self):
        import requests
        self.session.delete.side_effect = requests.Timeout()
        self.assertEqual(self.client.delete_chat_message("3003").status, "unknown")
        self.session.delete.assert_called_once()

class TwitchSlowModeTransportTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        save_twitch_credentials(self.root, {"client_id": "client-id", "client_secret": "secret"})
        self.oauth = Mock()
        self.oauth.store.status.return_value = {
            "connected": True, "user_id": "2002",
            "scopes": [MODERATION_SCOPE, "moderator:manage:chat_settings"],
        }
        self.oauth.get_valid_access_token.return_value = "access-token"
        self.session = Mock()
        self.client = TwitchModerationClient(self.root, "1001", self.oauth, session=self.session)

    def test_blocked_term_add_and_remove_use_scoped_helix_requests(self):
        self.oauth.store.status.return_value["scopes"].append("moderator:manage:blocked_terms")
        self.session.post.return_value = FakeResponse(200, {"data": [{"id": "term-1", "text": "bad phrase"}]})
        added = self.client.add_blocked_term("bad phrase")
        self.assertEqual(added.status, "sent")
        self.assertEqual(self.session.post.call_args.kwargs["json"], {"text": "bad phrase"})
        self.assertEqual(self.session.post.call_args.kwargs["params"], {"broadcaster_id": "1001", "moderator_id": "2002"})
        response = FakeResponse(200)
        self.session.delete.return_value = response
        removed = self.client.remove_blocked_term("term-1")
        self.assertEqual(removed.status, "sent")
        self.assertTrue(response.closed)
        self.assertEqual(self.session.delete.call_args.kwargs["params"], {"broadcaster_id": "1001", "moderator_id": "2002", "id": "term-1"})

        response = FakeResponse(200, {"data": []})
        self.session.delete.return_value = response
        self.assertEqual(self.client.remove_blocked_term("term-1").status, "unknown")
        self.assertTrue(response.closed)

        response = FakeResponse(204, chunks=[b"unexpected"])
        self.session.delete.return_value = response
        self.assertEqual(self.client.remove_blocked_term("term-1").status, "unknown")
        self.assertTrue(response.closed)

        response = FakeResponse(204)
        self.session.delete.return_value = response
        self.assertEqual(self.client.remove_blocked_term("term-1").status, "sent")
        self.assertTrue(response.closed)

    def test_blocked_term_requires_scope_and_validates_input(self):
        self.assertEqual(self.client.add_blocked_term("bad").status, "permanent_failure")
        self.assertEqual(self.client.add_blocked_term("").status, "rejected")
        self.assertEqual(self.client.remove_blocked_term("term-1").status, "permanent_failure")

    def test_manage_automod_message_posts_decision_and_accepts_204(self):
        self.oauth.store.status.return_value["scopes"].append("moderator:manage:automod")
        response = FakeResponse(204, None)
        self.session.post.return_value = response
        result = self.client.manage_automod_message("held-123", "ALLOW")
        self.assertEqual(result.status, "sent")
        call = self.session.post.call_args
        self.assertEqual(call.args[0], "https://api.twitch.tv/helix/moderation/automod/message")
        self.assertEqual(call.kwargs["json"], {"user_id": "2002", "msg_id": "held-123", "action": "ALLOW"})
        self.assertTrue(response.closed)

        response = FakeResponse(204, chunks=[b"unexpected"])
        self.session.post.return_value = response
        result = self.client.manage_automod_message("held-123", "DENY")
        self.assertEqual(result.status, "unknown")
        self.assertTrue(response.closed)

    def test_manage_automod_message_rejects_bad_input_or_missing_scope(self):
        self.oauth.store.status.return_value["scopes"].append("moderator:manage:automod")
        self.assertEqual(self.client.manage_automod_message("", "ALLOW").status, "rejected")
        self.assertEqual(self.client.manage_automod_message("held", "YES").status, "rejected")
        self.session.post.assert_not_called()
        self.oauth.store.status.return_value["scopes"].remove("moderator:manage:automod")
        self.assertEqual(self.client.manage_automod_message("held", "DENY").status, "permanent_failure")

    def test_automod_settings_update_uses_scoped_put_and_verifies_response(self):
        self.oauth.store.status.return_value["scopes"].append("moderator:manage:automod_settings")
        settings = {"overall_level": 3}
        response = FakeResponse(200, {"data": [{"broadcaster_id": "1001", "moderator_id": "2002", "overall_level": 3}]})
        self.session.put.return_value = response
        result = self.client.set_automod_settings(settings)
        self.assertEqual(result.status, "sent")
        call = self.session.put.call_args
        self.assertEqual(call.args[0], "https://api.twitch.tv/helix/moderation/automod/settings")
        self.assertEqual(call.kwargs["params"], {"broadcaster_id": "1001", "moderator_id": "2002"})
        self.assertEqual(call.kwargs["json"], settings)
        self.assertTrue(response.closed)

    def test_automod_settings_rejects_invalid_or_unscoped_requests(self):
        self.oauth.store.status.return_value["scopes"].append("moderator:manage:automod_settings")
        self.assertEqual(self.client.set_automod_settings({"overall_level": 5}).status, "rejected")
        self.assertEqual(self.client.set_automod_settings({"overall_level": True}).status, "rejected")
        self.assertEqual(self.client.set_automod_settings({"overall_level": 2, "swearing": 1}).status, "rejected")
        self.session.put.assert_not_called()
        self.oauth.store.status.return_value["scopes"].remove("moderator:manage:automod_settings")
        self.assertEqual(self.client.set_automod_settings({"overall_level": 2}).status, "permanent_failure")

    def test_shield_mode_requires_scope_and_verifies_returned_state(self):
        response = FakeResponse(200, {"data": [{"is_active": True}]})
        self.session.put.return_value = response
        result = self.client.set_shield_mode(True)
        self.assertEqual(result.status, "sent")
        call = self.session.put.call_args
        self.assertEqual(call.args[0], "https://api.twitch.tv/helix/moderation/shield_mode")
        self.assertEqual(call.kwargs["params"], {"broadcaster_id": "1001", "moderator_id": "2002"})
        self.assertEqual(call.kwargs["json"], {"is_active": True})
        self.assertTrue(response.closed)

    def test_shield_mode_rejects_missing_scope_and_unverified_acknowledgement(self):
        self.oauth.store.status.return_value["scopes"] = [MODERATION_SCOPE]
        self.assertEqual(self.client.set_shield_mode(True).status, "permanent_failure")
        self.oauth.store.status.return_value["scopes"].append("moderator:manage:shield_mode")
        self.session.put.return_value = FakeResponse(200, {"data": [{"is_active": False}]})
        self.assertEqual(self.client.set_shield_mode(True).status, "unknown")

    def test_slow_mode_enable_and_disable_use_scoped_patch(self):
        response = FakeResponse(204)
        self.session.patch.return_value = response
        self.assertEqual(self.client.set_slow_mode(True, 15).status, "sent")
        call = self.session.patch.call_args
        self.assertEqual(call.args[0], "https://api.twitch.tv/helix/chat/settings")
        self.assertEqual(call.kwargs["json"], {"slow_mode": True, "slow_mode_wait_time": 15})
        self.assertEqual(call.kwargs["params"], {"broadcaster_id": "1001", "moderator_id": "2002"})
        self.assertTrue(response.closed)
        self.assertEqual(self.client.set_slow_mode(False).status, "sent")
        self.assertEqual(self.session.patch.call_args.kwargs["json"], {"slow_mode": False})

    def test_slow_mode_requires_optional_scope_and_valid_settings(self):
        self.oauth.store.status.return_value["scopes"] = [MODERATION_SCOPE]
        self.assertEqual(self.client.set_slow_mode(True, 10).status, "permanent_failure")
        self.oauth.store.status.return_value["scopes"].append("moderator:manage:chat_settings")
        for enabled, wait in ((1, 10), (True, 2), (True, 121), (True, True)):
            self.assertEqual(self.client.set_slow_mode(enabled, wait).status, "rejected")
        self.session.patch.assert_not_called()

    def test_slow_mode_timeout_is_unknown_without_retry(self):
        import requests
        self.session.patch.side_effect = requests.Timeout()
        self.assertEqual(self.client.set_slow_mode(True, 10).status, "unknown")
        self.session.patch.assert_called_once()


class TwitchChatModeTransportTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        save_twitch_credentials(self.root, {"client_id": "client-id", "client_secret": "secret"})
        self.oauth = Mock()
        self.oauth.store.status.return_value = {"connected": True, "user_id": "2002",
            "scopes": [MODERATION_SCOPE, "moderator:manage:chat_settings"]}
        self.oauth.get_valid_access_token.return_value = "access-token"
        self.session = Mock()
        self.client = TwitchModerationClient(self.root, "1001", self.oauth, session=self.session)

    def test_follower_and_subscriber_modes_patch_expected_settings(self):
        self.session.patch.return_value = FakeResponse(204)
        self.assertEqual(self.client.set_chat_mode("follower", True, 60).status, "sent")
        self.assertEqual(self.session.patch.call_args.kwargs["json"], {"follower_mode": True, "follower_mode_duration": 60})
        self.assertEqual(self.client.set_chat_mode("follower", False).status, "sent")
        self.assertEqual(self.session.patch.call_args.kwargs["json"], {"follower_mode": False})
        self.assertEqual(self.client.set_chat_mode("subscriber", True).status, "sent")
        self.assertEqual(self.session.patch.call_args.kwargs["json"], {"subscriber_mode": True})
        self.assertEqual(self.client.set_chat_mode("emote", True).status, "sent")
        self.assertEqual(self.session.patch.call_args.kwargs["json"], {"emote_mode": True})
        self.assertEqual(self.client.set_chat_mode("unique_chat", True).status, "sent")
        self.assertEqual(self.session.patch.call_args.kwargs["json"], {"unique_chat_mode": True})
        self.assertEqual(self.client.set_chat_mode("emote", False).status, "sent")
        self.assertEqual(self.session.patch.call_args.kwargs["json"], {"emote_mode": False})
        self.assertEqual(self.client.set_chat_mode("non_moderator_delay", True, 4).status, "sent")
        self.assertEqual(self.session.patch.call_args.kwargs["json"], {"non_moderator_chat_delay": True, "non_moderator_chat_delay_duration": 4})
        self.assertEqual(self.client.set_chat_mode("non_moderator_delay", False).status, "sent")
        self.assertEqual(self.session.patch.call_args.kwargs["json"], {"non_moderator_chat_delay": False})

    def test_chat_modes_validate_scope_and_duration(self):
        self.assertEqual(self.client.set_chat_mode("unknown", True).status, "rejected")
        self.assertEqual(self.client.set_chat_mode([], True).status, "rejected")
        self.assertEqual(self.client.set_chat_mode({}, True).status, "rejected")
        self.assertEqual(self.client.set_chat_mode("follower", True, -1).status, "rejected")
        self.assertEqual(self.client.set_chat_mode("follower", True, 129601).status, "rejected")
        for invalid_delay in (0, 3, 7, True, "4"):
            self.assertEqual(self.client.set_chat_mode("non_moderator_delay", True, invalid_delay).status, "rejected")
        self.oauth.store.status.return_value["scopes"] = [MODERATION_SCOPE]
        self.assertEqual(self.client.set_chat_mode("subscriber", True).status, "permanent_failure")
        self.session.patch.assert_not_called()


class TwitchChatClearTransportTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        save_twitch_credentials(self.root, {"client_id": "client-id", "client_secret": "secret"})
        self.oauth = Mock()
        self.oauth.store.status.return_value = {
            "connected": True, "user_id": "2002",
            "scopes": [MODERATION_SCOPE, "moderator:manage:chat_messages"],
        }
        self.oauth.get_valid_access_token.return_value = "access-token"
        self.session = Mock()
        self.client = TwitchModerationClient(self.root, "1001", self.oauth, session=self.session)

    def test_clear_chat_requires_scope_and_confirms_204(self):
        response = FakeResponse(204)
        self.session.delete.return_value = response
        result = self.client.clear_chat()
        self.assertEqual(result.status, "sent")
        self.assertEqual(self.session.delete.call_args.kwargs["params"], {
            "broadcaster_id": "1001", "moderator_id": "2002",
        })
        self.assertTrue(response.closed)

        response = FakeResponse(204, chunks=[b"unexpected"])
        self.session.delete.return_value = response
        self.assertEqual(self.client.clear_chat().status, "unknown")
        self.assertTrue(response.closed)

    def test_clear_chat_missing_scope_fails_before_transport(self):
        self.oauth.store.status.return_value["scopes"] = [MODERATION_SCOPE]
        self.assertEqual(self.client.clear_chat().status, "permanent_failure")
        self.session.delete.assert_not_called()
        self.oauth.store.status.return_value["scopes"] = ["moderator:manage:chat_messages"]
        self.session.delete.return_value = FakeResponse(204)
        self.assertEqual(self.client.clear_chat().status, "sent")
        self.session.delete.assert_called_once()

    def test_clear_chat_timeout_and_server_error_are_unknown_without_retry(self):
        import requests
        self.session.delete.side_effect = requests.Timeout()
        self.assertEqual(self.client.clear_chat().status, "unknown")
        self.session.delete.assert_called_once()
        self.session.delete.side_effect = None
        self.session.delete.return_value = FakeResponse(503)
        self.assertEqual(self.client.clear_chat().status, "unknown")
        self.assertEqual(self.session.delete.call_count, 2)


class TwitchPinnedChatTransportTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        save_twitch_credentials(self.root, {"client_id": "client-id", "client_secret": "secret"})
        self.oauth = Mock()
        self.oauth.store.status.return_value = {
            "connected": True, "user_id": "2002",
            "scopes": [MODERATION_SCOPE, "moderator:manage:chat_messages"],
        }
        self.oauth.get_valid_access_token.return_value = "access-token"
        self.session = Mock()
        self.client = TwitchModerationClient(self.root, "1001", self.oauth, session=self.session)

    def test_get_pinned_message_returns_structured_payload_and_empty_state(self):
        self.oauth.store.status.return_value["scopes"] = ["moderator:read:chat_messages"]
        response = FakeResponse(200, {"data": [{
            "message_id": "msg-abc", "broadcaster_id": "1001",
            "sender_user_id": "3003", "sender_user_login": "viewer",
            "sender_user_name": "Viewer", "pinned_by_user_id": "2002",
            "pinned_by_user_login": "moderator", "pinned_by_user_name": "Mod",
            "message": {"text": "Hello chat", "fragments": [{"type": "text", "text": "Hello chat"}]},
            "starts_at": "2026-12-27T12:00:00Z", "ends_at": None,
            "updated_at": "2026-12-27T12:00:00Z",
        }]})
        self.session.get.return_value = response
        result = self.client.get_pinned_chat_message()
        self.assertEqual(result["found"], True)
        self.assertEqual(result["message_id"], "msg-abc")
        self.assertEqual(result["message_text"], "Hello chat")
        self.assertEqual(result["fragments"], [{"type": "text", "text": "Hello chat"}])
        self.assertTrue(response.closed)
        self.session.get.return_value = FakeResponse(200, {"data": []})
        self.assertEqual(self.client.get_pinned_chat_message(), {"found": False, "broadcaster_id": "1001"})
        self.assertEqual(self.session.get.call_args.kwargs["params"], {"broadcaster_id": "1001", "moderator_id": "2002"})

    def test_get_pinned_message_treats_timeout_statuses_as_retryable(self):
        self.oauth.store.status.return_value["scopes"] = ["moderator:read:chat_messages"]
        for status in (408, 425):
            with self.subTest(status=status):
                response = FakeResponse(status)
                self.session.get.return_value = response
                result = self.client.get_pinned_chat_message()
                self.assertEqual(result.status, "retryable_failure")
                self.assertTrue(response.closed)

    def test_get_pinned_message_rejects_excessively_nested_json_safely(self):
        self.oauth.store.status.return_value["scopes"] = ["moderator:read:chat_messages"]
        response = FakeResponse(200, chunks=[b"[" * 1200 + b"0" + b"]" * 1200])
        self.session.get.return_value = response
        result = self.client.get_pinned_chat_message()
        self.assertEqual(result.status, "permanent_failure")
        self.assertTrue(response.closed)

    def test_get_pinned_message_classifies_interrupted_response_stream_as_retryable(self):
        import requests
        self.oauth.store.status.return_value["scopes"] = ["moderator:read:chat_messages"]

        def interrupted():
            yield b'{"data":'
            raise requests.exceptions.ChunkedEncodingError("connection dropped")

        response = FakeResponse(200, chunks=interrupted())
        self.session.get.return_value = response
        result = self.client.get_pinned_chat_message()
        self.assertEqual(result.status, "retryable_failure")
        self.assertTrue(response.closed)

    def test_get_pinned_message_rejects_bad_scope_and_malformed_payload(self):
        self.oauth.store.status.return_value["scopes"] = [MODERATION_SCOPE]
        self.assertEqual(self.client.get_pinned_chat_message().status, "permanent_failure")
        self.session.get.assert_not_called()
        self.oauth.store.status.return_value["scopes"] = ["moderator:read:chat_messages"]
        self.session.get.return_value = FakeResponse(200, {"data": [{"message_id": "x", "broadcaster_id": "other"}]})
        self.assertEqual(self.client.get_pinned_chat_message().status, "permanent_failure")

    def test_get_pinned_message_rejects_malformed_message_ids_and_closes_response(self):
        self.oauth.store.status.return_value["scopes"] = ["moderator:read:chat_messages"]
        for message_id in ("", " leading", "trailing ", "line\\nbreak", "nul\\x00", "café", "x" * 257):
            response = FakeResponse(200, {"data": [{
                "message_id": message_id, "broadcaster_id": "1001",
            }]})
            self.session.get.return_value = response
            result = self.client.get_pinned_chat_message()
            self.assertEqual(result.status, "permanent_failure", repr(message_id))
            self.assertTrue(response.closed, repr(message_id))

        response = FakeResponse(200, {"data": [{
            "message_id": "A1-_9", "broadcaster_id": "1001",
        }]})
        self.session.get.return_value = response
        result = self.client.get_pinned_chat_message()
        self.assertEqual(result["message_id"], "A1-_9")
        self.assertTrue(response.closed)

    def test_pin_update_and_unpin_use_helix_contract(self):
        for method, operation, duration in (
            ("put", self.client.pin_chat_message, 300),
            ("patch", self.client.update_pinned_chat_message, None),
            ("delete", self.client.unpin_chat_message, None),
        ):
            response = FakeResponse(204)
            getattr(self.session, method).return_value = response
            result = operation("msg-abc", duration) if method != "delete" else operation("msg-abc")
            self.assertEqual(result.status, "sent")
            params = getattr(self.session, method).call_args.kwargs["params"]
            self.assertEqual(params["broadcaster_id"], "1001")
            self.assertEqual(params["moderator_id"], "2002")
            self.assertEqual(params["message_id"], "msg-abc")
            if duration is not None:
                self.assertEqual(params["duration_seconds"], duration)
            else:
                self.assertNotIn("duration_seconds", params)
            self.assertTrue(response.closed)

            response = FakeResponse(204, chunks=[b"unexpected"])
            getattr(self.session, method).return_value = response
            result = operation("msg-abc", duration) if method != "delete" else operation("msg-abc")
            self.assertEqual(result.status, "unknown", method)
            self.assertTrue(response.closed, method)

    def test_pin_mutation_timeout_statuses_are_unknown(self):
        self.oauth.store.status.return_value["scopes"] = ["moderator:manage:chat_messages"]
        for method, operation in (
            ("put", self.client.pin_chat_message),
            ("patch", self.client.update_pinned_chat_message),
            ("delete", self.client.unpin_chat_message),
        ):
            for status in (408, 425):
                with self.subTest(method=method, status=status):
                    response = FakeResponse(status)
                    getattr(self.session, method).return_value = response
                    result = operation("msg-abc", 300) if method == "put" else (
                        operation("msg-abc", 300) if method == "patch"
                        else operation("msg-abc")
                    )
                    self.assertEqual(result.status, "unknown")
                    self.assertTrue(response.closed)

    def test_pin_duration_and_message_id_are_validated_before_transport(self):
        for duration in (True, 29, 1801, "300"):
            self.assertEqual(self.client.pin_chat_message("msg-abc", duration).status, "rejected")
        self.session.reset_mock()
        self.assertEqual(self.client.pin_chat_message("bad\nmessage").status, "rejected")
        self.session.put.assert_not_called()

    def test_pin_requires_scope_and_preserves_ambiguous_outcome(self):
        self.oauth.store.status.return_value["scopes"] = [MODERATION_SCOPE]
        self.assertEqual(self.client.pin_chat_message("msg-abc").status, "permanent_failure")
        self.session.put.assert_not_called()
        self.oauth.store.status.return_value["scopes"] = ["moderator:manage:chat_messages"]
        self.session.put.return_value = FakeResponse(204)
        self.assertEqual(self.client.pin_chat_message("msg-abc").status, "sent")
        self.session.put.reset_mock()
        self.oauth.store.status.return_value["scopes"] = [MODERATION_SCOPE, "moderator:manage:chat_messages"]
        import requests
        self.session.put.side_effect = requests.Timeout()
        self.assertEqual(self.client.pin_chat_message("msg-abc").status, "unknown")
        self.session.put.assert_called_once()
        self.session.put.side_effect = None
        self.session.put.return_value = FakeResponse(503)
        self.assertEqual(self.client.pin_chat_message("msg-abc").status, "unknown")


class TwitchAnnouncementTransportTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        save_twitch_credentials(self.root, {"client_id": "client-id", "client_secret": "secret"})
        self.oauth = Mock()
        self.oauth.store.status.return_value = {
            "connected": True, "user_id": "2002",
            "scopes": [MODERATION_SCOPE, "moderator:manage:announcements"],
        }
        self.oauth.get_valid_access_token.return_value = "access-token"
        self.session = Mock()
        self.client = TwitchModerationClient(self.root, "1001", self.oauth, session=self.session)

    def test_announcement_requires_empty_204_acknowledgement(self):
        response = FakeResponse(204)
        self.session.post.return_value = response
        result = self.client.send_announcement("Welcome!", "purple")
        self.assertEqual(result.status, "sent")
        self.assertEqual(self.session.post.call_args.kwargs["params"], {
            "broadcaster_id": "1001", "moderator_id": "2002",
        })
        self.assertEqual(self.session.post.call_args.kwargs["json"], {
            "message": "Welcome!", "color": "purple",
        })
        self.assertTrue(response.closed)

        response = FakeResponse(204, chunks=[b"unexpected"])
        self.session.post.return_value = response
        self.assertEqual(self.client.send_announcement("Welcome!").status, "unknown")
        self.assertTrue(response.closed)

    def test_announcement_rejects_missing_scope_and_invalid_input(self):
        self.oauth.store.status.return_value["scopes"] = [MODERATION_SCOPE]
        self.assertEqual(self.client.send_announcement("Hello").status, "permanent_failure")
        self.oauth.store.status.return_value["scopes"].append("moderator:manage:announcements")
        self.assertEqual(self.client.send_announcement(" " * 3).status, "rejected")
        self.assertEqual(self.client.send_announcement("Hello", "rainbow").status, "rejected")
        self.session.post.assert_not_called()

    def test_announcement_timeout_is_unknown_without_retry(self):
        import requests
        self.session.post.side_effect = requests.Timeout()
        self.assertEqual(self.client.send_announcement("Hello").status, "unknown")
        self.session.post.assert_called_once()



    def test_chat_message_scope_does_not_depend_on_banned_users_scope(self):
        self.oauth.store.status.return_value.update(scopes=["moderator:manage:chat_messages"])
        self.session.delete.return_value = FakeResponse(204)
        result = self.client.delete_chat_message("987654")
        self.assertEqual(result.status, "sent")
        self.assertEqual(self.session.delete.call_args.kwargs["params"], {
            "broadcaster_id": "1001", "moderator_id": "2002", "message_id": "987654",
        })

    def test_shoutout_scope_does_not_depend_on_banned_users_scope(self):
        self.oauth.store.status.return_value.update(scopes=["moderator:manage:shoutouts"])
        self.session.post.return_value = FakeResponse(204)
        result = self.client.create_shoutout("3003")
        self.assertEqual(result.status, "sent")
        self.assertEqual(self.session.post.call_args.kwargs["params"], {
            "from_broadcaster_id": "1001", "to_broadcaster_id": "3003", "moderator_id": "2002",
        })

if __name__ == "__main__":
    unittest.main()


class TwitchBlockedTermIdentifierValidationTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        save_twitch_credentials(self.root, {"client_id": "client-id", "client_secret": "secret"})
        self.oauth = Mock()
        self.oauth.store.status.return_value = {
            "connected": True, "user_id": "2002",
            "scopes": ["moderator:manage:blocked_terms"],
        }
        self.oauth.get_valid_access_token.return_value = "access-token"
        self.session = Mock()
        self.client = TwitchModerationClient(self.root, "1001", self.oauth, session=self.session)

    def test_remove_rejects_malformed_term_ids_before_dispatch(self):
        for term_id in ("", "abc", "１２３", "١٢٣", "123 ", " 123", "1\n2", "9" * 65):
            with self.subTest(term_id=repr(term_id)):
                self.assertEqual(self.client.remove_blocked_term(term_id).status, "rejected")
        self.session.delete.assert_not_called()

    def test_remove_accepts_bounded_ascii_decimal_term_id(self):
        self.session.delete.return_value = FakeResponse(204)
        result = self.client.remove_blocked_term("123456789")
        self.assertEqual(result.status, "sent")
        self.assertEqual(
            self.session.delete.call_args.kwargs["params"],
            {"broadcaster_id": "1001", "moderator_id": "2002", "id": "123456789"},
        )

    def test_add_still_accepts_multiword_term_text(self):
        self.session.post.return_value = FakeResponse(200, {"data": [{"text": "spam phrase", "id": "123"}]})
        result = self.client.add_blocked_term("spam phrase")
        self.assertEqual(result.status, "sent")
        self.assertEqual(self.session.post.call_args.kwargs["json"], {"text": "spam phrase"})

    def test_add_rejects_unsafe_returned_term_identifiers_as_unknown(self):
        for term_id in ("", "bad id", "bad\\nterm", "x" * 65, "消息"):
            with self.subTest(term_id=repr(term_id)):
                self.session.post.return_value = FakeResponse(200, {
                    "data": [{"text": "spam phrase", "id": term_id}]
                })
                self.assertEqual(self.client.add_blocked_term("spam phrase").status, "unknown")


class TwitchAutoModMessageIdentifierValidationTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        save_twitch_credentials(self.root, {"client_id": "client-id", "client_secret": "secret"})
        self.oauth = Mock()
        self.oauth.store.status.return_value = {
            "connected": True, "user_id": "2002", "scopes": ["moderator:manage:automod"]
        }
        self.oauth.get_valid_access_token.return_value = "access-token"
        self.session = Mock()
        self.client = TwitchModerationClient(self.root, "1001", self.oauth, session=self.session)

    def test_automod_rejects_non_ascii_whitespace_and_control_message_ids_before_dispatch(self):
        for message_id in ("", " held", "held ", "held\nmessage", "held\x00", "消息", "x" * 257):
            with self.subTest(message_id=repr(message_id)):
                result = self.client.manage_automod_message(message_id, "ALLOW")
                self.assertEqual(result.status, "rejected")
        self.session.post.assert_not_called()

    def test_automod_accepts_bounded_ascii_message_identifier(self):
        self.session.post.return_value = FakeResponse(204)
        result = self.client.manage_automod_message("held-message_123", "DENY")
        self.assertEqual(result.status, "sent")
        self.assertEqual(self.session.post.call_args.kwargs["json"]["msg_id"], "held-message_123")



class TwitchChatSettingsAcknowledgementTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        save_twitch_credentials(self.root, {"client_id": "client-id", "client_secret": "secret"})
        self.oauth = Mock()
        self.oauth.store.status.return_value = {
            "connected": True, "user_id": "2002",
            "scopes": ["moderator:manage:chat_settings", "user:manage:chat_color"],
        }
        self.oauth.get_valid_access_token.return_value = "access-token"
        self.session = Mock()
        self.client = TwitchModerationClient(self.root, "1001", self.oauth, session=self.session)

    def test_chat_settings_mutations_require_empty_204_acknowledgements(self):
        operations = (
            (self.client.set_slow_mode, (True, 30), "patch"),
            (self.client.set_chat_color, ("blue",), "put"),
            (self.client.set_chat_mode, ("follower", True, 10), "patch"),
        )
        for operation, args, method in operations:
            with self.subTest(operation=operation.__name__):
                response = FakeResponse(204)
                getattr(self.session, method).return_value = response
                self.assertEqual(operation(*args).status, "sent")
                self.assertTrue(response.closed)

                response = FakeResponse(204, chunks=[b"unexpected"])
                getattr(self.session, method).return_value = response
                self.assertEqual(operation(*args).status, "unknown")
                self.assertTrue(response.closed)
