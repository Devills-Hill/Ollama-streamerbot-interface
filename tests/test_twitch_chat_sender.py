"""Offline tests for native Twitch Helix chat delivery."""
import unittest
import requests
import threading
import tempfile
import stat
from pathlib import Path

from provider_contracts import OutboundMessage
from twitch_chat_sender import SEND_CHAT_URL, TwitchChatSender
from twitch_user_oauth import TwitchUserOAuthError, TwitchUserOAuthTransientError


class FakeStore:
    def __init__(self, connected=True, scopes=None, user_id="bot-1"):
        self.value = {"connected": connected, "user_id": user_id,
                      "scopes": scopes if scopes is not None else ["user:write:chat"]}

    def status(self):
        return self.value


class FakeTokens:
    def __init__(self, token="user-token"):
        self.store = FakeStore()
        self.token = token
        self.calls = 0

    def get_valid_access_token(self):
        self.calls += 1
        return self.token


class FakeResponse:
    def __init__(self, status=200, payload=None, chunks=None, headers=None):
        self.status_code = status
        self.headers = headers or {}
        self.payload = payload if payload is not None else {
            "data": [{"is_sent": True, "message_id": "msg-1"}]
        }
        self.chunks = chunks
        self.closed = False

    def iter_content(self, chunk_size=4096):
        if self.chunks is not None:
            yield from self.chunks
        else:
            import json
            yield json.dumps(self.payload).encode("utf-8")

    def close(self):
        self.closed = True


class FakeSession:
    def __init__(self, response=None, error=None):
        self.response = response or FakeResponse()
        self.error = error
        self.calls = []

    def post(self, url, **kwargs):
        self.calls.append((url, kwargs))
        if self.error:
            raise self.error
        return self.response


class TwitchChatSenderTests(unittest.TestCase):
    def test_constructor_rejects_control_characters_in_http_identity_fields(self):
        for client_id, broadcaster_id in (
            ("client\\nforged", "channel-1"),
            ("client-1", "channel\\rforged"),
            ("bad\\x00client", "channel-1"),
            ("client-1", "bad\\ud800channel"),
        ):
            with self.subTest(client_id=client_id, broadcaster_id=broadcaster_id):
                with self.assertRaises(ValueError):
                    TwitchChatSender(client_id, FakeTokens(), broadcaster_id)

    def make_sender(self, response=None, error=None, tokens=None):
        tokens = tokens or FakeTokens()
        session = FakeSession(response, error)
        return TwitchChatSender("client-1", tokens, "channel-1", session=session), session, tokens

    def test_delivery_metrics_survive_sender_restart_in_private_atomic_store(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "twitch-chat-delivery-metrics.json"
            first = TwitchChatSender(
                "client-1", FakeTokens(), "channel-1",
                session=FakeSession(), metrics_path=path,
            )
            first.send_chat(OutboundMessage("twitch", "first"))
            first.send_chat(OutboundMessage("twitch", "second"))
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
            restarted = TwitchChatSender(
                "client-1", FakeTokens(), "channel-1",
                session=FakeSession(), metrics_path=path,
            )
            self.assertEqual(restarted.delivery_health(), {
                "attempts": 2, "sent": 2, "rejected": 0,
                "retryable_failure": 0, "permanent_failure": 0, "unknown": 0,
            })
            restarted.send_chat(OutboundMessage("twitch", "third"))
            self.assertEqual(TwitchChatSender(
                "client-1", FakeTokens(), "channel-1",
                session=FakeSession(), metrics_path=path,
            ).delivery_health()["attempts"], 3)

    def test_delivery_metrics_merge_concurrent_sender_instances(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "twitch-chat-delivery-metrics.json"
            senders = [
                TwitchChatSender("client-1", FakeTokens(), "channel-1",
                                 session=FakeSession(), metrics_path=path)
                for _ in range(4)
            ]
            barrier = threading.Barrier(40)
            errors = []

            def send(index):
                try:
                    barrier.wait(timeout=5)
                    result = senders[index % len(senders)].send_chat(
                        OutboundMessage("twitch", f"message-{index}")
                    )
                    if result.status != "sent":
                        errors.append(result.status)
                except Exception as exc:
                    errors.append(type(exc).__name__)

            workers = [threading.Thread(target=send, args=(index,)) for index in range(40)]
            for worker in workers:
                worker.start()
            for worker in workers:
                worker.join(timeout=10)
            self.assertTrue(all(not worker.is_alive() for worker in workers))
            self.assertEqual(errors, [])
            # A long-lived worker must observe writes committed after its
            # constructor loaded the original empty metrics snapshot.
            self.assertEqual(senders[0].delivery_health()["attempts"], 40)
            persisted = TwitchChatSender(
                "client-1", FakeTokens(), "channel-1",
                session=FakeSession(), metrics_path=path,
            ).delivery_health()
            self.assertEqual(persisted, {
                "attempts": 40, "sent": 40, "rejected": 0,
                "retryable_failure": 0, "permanent_failure": 0, "unknown": 0,
            })


    def test_metrics_storage_failure_never_changes_chat_delivery_result(self):
        with tempfile.TemporaryDirectory() as root:
            directory_as_file = Path(root) / "metrics-directory"
            directory_as_file.mkdir()
            sender = TwitchChatSender(
                "client-1", FakeTokens(), "channel-1",
                session=FakeSession(), metrics_path=directory_as_file,
            )
            result = sender.send_chat(OutboundMessage("twitch", "still delivered"))
            self.assertEqual(result.status, "sent")
            self.assertEqual(sender.delivery_health()["sent"], 1)

    def test_failed_local_metrics_write_does_not_hide_sibling_worker_totals(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "twitch-chat-delivery-metrics.json"
            first = TwitchChatSender(
                "client-1", FakeTokens(), "channel-1",
                session=FakeSession(), metrics_path=path,
            )
            def fail_metrics(_status):
                raise OSError("metrics disk unavailable")
            first._persist_delivery_metrics = fail_metrics
            first.send_chat(OutboundMessage("twitch", "unpersisted one"))
            first.send_chat(OutboundMessage("twitch", "unpersisted two"))

            sibling = TwitchChatSender(
                "client-1", FakeTokens(), "channel-1",
                session=FakeSession(), metrics_path=path,
            )
            sibling.send_chat(OutboundMessage("twitch", "durable sibling"))

            self.assertEqual(first.delivery_health(), {
                "attempts": 1, "sent": 1, "rejected": 0,
                "retryable_failure": 0, "permanent_failure": 0, "unknown": 0,
            })

    def test_unexpected_metrics_persistence_error_cannot_override_confirmed_send(self):
        sender, session, _ = self.make_sender()
        def fail_metrics(status):
            raise RuntimeError("metrics adapter failed")
        sender._persist_delivery_metrics = fail_metrics
        result = sender.send_chat(OutboundMessage("twitch", "confirmed delivery"))
        self.assertEqual(result.status, "sent")
        self.assertEqual(sender.delivery_health()["sent"], 1)
        self.assertEqual(len(session.calls), 1)


    def test_fatal_metrics_fsync_failure_propagates_after_confirmed_chat_send(self):
        from unittest.mock import patch

        for control_exception in (KeyboardInterrupt, SystemExit):
            with self.subTest(exception=control_exception.__name__):
                with tempfile.TemporaryDirectory() as root:
                    path = Path(root) / "twitch-chat-delivery-metrics.json"
                    sender = TwitchChatSender(
                        "client-1", FakeTokens(), "channel-1",
                        session=FakeSession(), metrics_path=path,
                    )
                    with patch("twitch_chat_sender.os.fsync",
                               side_effect=control_exception("metrics fsync interrupted")):
                        with self.assertRaises(control_exception):
                            sender.send_chat(OutboundMessage("twitch", "confirmed before metrics interruption"))
                    # The HTTP request was already made and is not retried.
                    self.assertEqual(len(sender.session.calls), 1)

    def test_invalid_or_inconsistent_persisted_metrics_fail_closed(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "twitch-chat-delivery-metrics.json"
            path.write_text('{"attempts":9,"sent":1}', encoding="utf-8")
            path.chmod(0o600)
            sender = TwitchChatSender(
                "client-1", FakeTokens(), "channel-1",
                session=FakeSession(), metrics_path=path,
            )
            self.assertEqual(sender.delivery_health(), {
                "attempts": 0, "sent": 0, "rejected": 0,
                "retryable_failure": 0, "permanent_failure": 0, "unknown": 0,
            })

    def test_delivery_metrics_normalize_json_recursion_failure(self):
        from unittest.mock import patch

        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "twitch-chat-delivery-metrics.json"
            path.write_text('{"attempts":0,"sent":0,"rejected":0,"retryable_failure":0,"permanent_failure":0,"unknown":0}', encoding="utf-8")
            path.chmod(0o600)
            with patch("twitch_chat_sender.json.loads", side_effect=RecursionError("parser nesting limit")):
                sender = TwitchChatSender(
                    "client-1", FakeTokens(), "channel-1",
                    session=FakeSession(), metrics_path=path,
                )
                self.assertEqual(sender.delivery_health(), {
                    "attempts": 0, "sent": 0, "rejected": 0,
                    "retryable_failure": 0, "permanent_failure": 0, "unknown": 0,
                })

    def test_delivery_metrics_reject_duplicate_keys_and_nonstandard_numbers(self):
        invalid_documents = (
            '{"attempts":1,"attempts":1,"sent":1,"rejected":0,"retryable_failure":0,"permanent_failure":0,"unknown":0}',
            '{"attempts":1,"sent":1,"rejected":0,"retryable_failure":0,"permanent_failure":0,"unknown":0,"nested":{"x":1,"x":2}}',
            '{"attempts":NaN,"sent":0,"rejected":0,"retryable_failure":0,"permanent_failure":0,"unknown":0}',
            '{"attempts":1,"sent":Infinity,"rejected":0,"retryable_failure":0,"permanent_failure":0,"unknown":0}',
        )
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "twitch-chat-delivery-metrics.json"
            for document in invalid_documents:
                with self.subTest(document=document):
                    path.write_text(document, encoding="utf-8")
                    path.chmod(0o600)
                    sender = TwitchChatSender(
                        "client-1", FakeTokens(), "channel-1",
                        session=FakeSession(), metrics_path=path,
                    )
                    self.assertEqual(sender.delivery_health(), {
                        "attempts": 0, "sent": 0, "rejected": 0,
                        "retryable_failure": 0, "permanent_failure": 0, "unknown": 0,
                    })
    def test_delivery_metrics_count_confirmed_rejected_retryable_unknown_and_permanent(self):
        sender, session, tokens = self.make_sender()
        self.assertEqual(sender.send_chat(OutboundMessage("twitch", "sent")).status, "sent")
        session.response = FakeResponse(status=400)
        self.assertEqual(sender.send_chat(OutboundMessage("twitch", "rejected")).status, "rejected")
        session.response = FakeResponse(status=500)
        self.assertEqual(sender.send_chat(OutboundMessage("twitch", "unknown")).status, "unknown")
        session.response = FakeResponse(status=429, headers={"Retry-After": "invalid"})
        with sender._cooldown_lock:
            sender._cooldown_until = 0.0
        self.assertEqual(sender.send_chat(OutboundMessage("twitch", "limited")).status, "retryable_failure")
        with sender._cooldown_lock:
            sender._cooldown_until = 0.0
        tokens.store.value["connected"] = False
        self.assertEqual(sender.send_chat(OutboundMessage("twitch", "offline")).status, "permanent_failure")
        self.assertEqual(sender.delivery_health(), {
            "attempts": 5, "sent": 1, "rejected": 1,
            "retryable_failure": 1, "permanent_failure": 1, "unknown": 1,
        })

    def test_sends_with_authorized_bot_identity_and_user_token(self):
        sender, session, _ = self.make_sender()
        result = sender.send_chat(OutboundMessage("twitch", "hello"))
        self.assertEqual(result.status, "sent")
        self.assertEqual(result.delivery_id, "msg-1")
        url, call = session.calls[0]
        self.assertEqual(url, SEND_CHAT_URL)
        self.assertEqual(call["headers"], {"Authorization": "Bearer user-token", "Client-Id": "client-1"})
        self.assertEqual(call["json"], {
            "broadcaster_id": "channel-1", "sender_id": "bot-1", "message": "hello"
        })
        self.assertEqual(call["timeout"], (5, 15))
        self.assertTrue(call["stream"])
        self.assertTrue(session.response.closed)

    def test_bound_bot_identity_rejects_reauthorized_different_account(self):
        sender, session, tokens = self.make_sender()
        sender.bind_bot_identity("bot-1")
        self.assertEqual(sender.send_chat(OutboundMessage("twitch", "hello")).status, "sent")
        self.assertEqual(len(session.calls), 1)
        tokens.store.value["user_id"] = "bot-2"
        result = sender.send_chat(OutboundMessage("twitch", "hello again"))
        self.assertEqual(result.status, "permanent_failure")
        self.assertIn("does not match the channel", result.detail)
        self.assertEqual(len(session.calls), 1)
        with self.assertRaises(RuntimeError):
            sender.bind_bot_identity("bot-3")

    def test_sender_identity_change_during_token_refresh_blocks_http_send(self):
        class ReconnectedTokens(FakeTokens):
            def get_valid_access_token(self):
                token = super().get_valid_access_token()
                self.store.value["user_id"] = "different-account"
                return token

        tokens = ReconnectedTokens()
        sender, session, _ = self.make_sender(tokens=tokens)
        result = sender.send_chat(OutboundMessage("twitch", "must not cross accounts"))
        self.assertEqual(result.status, "permanent_failure")
        self.assertIn("changed during authorization", result.detail)
        self.assertEqual(session.calls, [])

    def test_close_failure_does_not_mask_confirmed_delivery(self):
        class CloseFailureResponse(FakeResponse):
            def close(self):
                raise OSError("private close failure")
        response = CloseFailureResponse()
        sender, _, _ = self.make_sender(response)
        result = sender.send_chat(OutboundMessage("twitch", "hello"))
        self.assertEqual(result.status, "sent")
        self.assertEqual(result.delivery_id, "msg-1")

    def test_explicit_broadcaster_sender_uses_broadcaster_token_and_identity(self):
        broadcaster = FakeTokens()
        broadcaster.store.status.return_value = {
            "connected": True, "user_id": "channel-1", "scopes": ["user:write:chat"],
        }
        broadcaster.get_valid_access_token.return_value = "broadcaster-token"
        session = FakeSession()
        sender = TwitchChatSender("client-1", FakeTokens(), "channel-1",
                                  broadcaster_token_provider=broadcaster, session=session)
        result = sender.send_chat(OutboundMessage("twitch", "hello as channel", bot=False))
        self.assertEqual(result.status, "sent")
        self.assertEqual(session.calls[0][1]["headers"]["Authorization"], "Bearer broadcaster-token")
        self.assertEqual(session.calls[0][1]["json"]["sender_id"], "channel-1")

    def test_broadcaster_sender_fails_closed_when_identity_does_not_match_channel(self):
        broadcaster = FakeTokens()
        broadcaster.store.status.return_value = {
            "connected": True, "user_id": "other-channel", "scopes": ["user:write:chat"],
        }
        session = FakeSession()
        sender = TwitchChatSender("client-1", FakeTokens(), "channel-1",
                                  broadcaster_token_provider=broadcaster, session=session)
        result = sender.send_chat(OutboundMessage("twitch", "must not send", bot=False))
        self.assertEqual(result.status, "permanent_failure")
        self.assertEqual(session.calls, [])

    def test_opt_in_fallback_uses_broadcaster_when_bot_is_disconnected(self):
        bot = FakeTokens()
        bot.store.value["connected"] = False
        broadcaster = FakeTokens("broadcaster-token")
        broadcaster.store.value["user_id"] = "channel-1"
        session = FakeSession()
        sender = TwitchChatSender("client-1", bot, "channel-1",
                                  broadcaster_token_provider=broadcaster, session=session)
        result = sender.send_chat(OutboundMessage(
            "twitch", "fallback", bot=True, allow_sender_fallback=True,
        ))
        self.assertEqual(result.status, "sent")
        self.assertEqual(len(session.calls), 1)
        self.assertEqual(session.calls[0][1]["headers"]["Authorization"], "Bearer broadcaster-token")
        self.assertEqual(session.calls[0][1]["json"]["sender_id"], "channel-1")

    def test_opt_in_fallback_uses_broadcaster_when_bot_lacks_chat_scope(self):
        bot = FakeTokens()
        bot.store.value["scopes"] = ["user:read:chat"]
        broadcaster = FakeTokens("broadcaster-token")
        broadcaster.store.value["user_id"] = "channel-1"
        session = FakeSession()
        sender = TwitchChatSender("client-1", bot, "channel-1",
                                  broadcaster_token_provider=broadcaster, session=session)
        result = sender.send_chat(OutboundMessage(
            "twitch", "fallback for missing scope", bot=True, allow_sender_fallback=True,
        ))
        self.assertEqual(result.status, "sent")
        self.assertEqual(len(session.calls), 1)
        self.assertEqual(session.calls[0][1]["headers"]["Authorization"], "Bearer broadcaster-token")
        self.assertEqual(session.calls[0][1]["json"]["sender_id"], "channel-1")

    def test_fallback_does_not_send_when_alternate_lacks_chat_scope(self):
        bot = FakeTokens()
        bot.store.value["connected"] = False
        broadcaster = FakeTokens("broadcaster-token")
        broadcaster.store.value["user_id"] = "channel-1"
        broadcaster.store.value["scopes"] = ["user:read:chat"]
        session = FakeSession()
        sender = TwitchChatSender("client-1", bot, "channel-1",
                                  broadcaster_token_provider=broadcaster, session=session)
        result = sender.send_chat(OutboundMessage(
            "twitch", "must not send", bot=True, allow_sender_fallback=True,
        ))
        self.assertEqual(result.status, "permanent_failure")
        self.assertEqual(session.calls, [])

    def test_sender_fallback_is_disabled_by_default(self):
        bot = FakeTokens()
        bot.store.value["scopes"] = ["user:read:chat"]
        broadcaster = FakeTokens("broadcaster-token")
        broadcaster.store.value["user_id"] = "channel-1"
        session = FakeSession()
        sender = TwitchChatSender("client-1", bot, "channel-1",
                                  broadcaster_token_provider=broadcaster, session=session)
        result = sender.send_chat(OutboundMessage("twitch", "no fallback"))
        self.assertEqual(result.status, "permanent_failure")
        self.assertEqual(session.calls, [])

    def test_sender_fallback_never_occurs_after_send_attempt(self):
        bot = FakeTokens()
        broadcaster = FakeTokens("broadcaster-token")
        broadcaster.store.value["user_id"] = "channel-1"
        session = FakeSession(error=requests.Timeout("ambiguous"))
        sender = TwitchChatSender("client-1", bot, "channel-1",
                                  broadcaster_token_provider=broadcaster, session=session)
        result = sender.send_chat(OutboundMessage(
            "twitch", "must not duplicate", allow_sender_fallback=True,
        ))
        self.assertEqual(result.status, "unknown")
        self.assertEqual(len(session.calls), 1)
        self.assertEqual(broadcaster.calls, 0)

    def test_invalid_reply_parent_message_ids_are_rejected_before_network(self):
        for parent_id in ("", "parent id", "parent\\nforged", "é" * 4, "x" * 257):
            with self.subTest(parent_id=parent_id):
                sender, session, _ = self.make_sender()
                result = sender.send_chat(OutboundMessage(
                    "twitch", "hello", reply_parent_message_id=parent_id, reply_channel_id="channel-1",
                ))
                self.assertEqual(result.status, "rejected")
                self.assertEqual(session.calls, [])

    def test_rejects_unbound_reply_channel_before_network(self):
        sender, session, _ = self.make_sender()
        result = sender.send_chat(OutboundMessage(
            "twitch", "reply text", reply_parent_message_id="parent-message-7",
        ))
        self.assertEqual(result.status, "rejected")
        self.assertEqual(session.calls, [])

    def test_rejects_reply_channel_mismatch_before_network(self):
        sender, session, _ = self.make_sender()
        result = sender.send_chat(OutboundMessage(
            "twitch", "reply text", reply_parent_message_id="parent-message-7",
            reply_channel_id="another-channel",
        ))
        self.assertEqual(result.status, "rejected")
        self.assertEqual(session.calls, [])

    def test_sends_reply_parent_message_id_to_twitch(self):
        sender, session, _ = self.make_sender()
        result = sender.send_chat(OutboundMessage(
            "twitch", "reply text", reply_parent_message_id="parent-message-7", reply_channel_id="channel-1",
        ))
        self.assertEqual(result.status, "sent")
        self.assertEqual(session.calls[0][1]["json"], {
            "broadcaster_id": "channel-1", "sender_id": "bot-1",
            "message": "reply text", "reply_parent_message_id": "parent-message-7",
        })


    def test_non_utf8_acknowledgement_is_unknown_and_closed(self):
        response = FakeResponse(chunks=['{"data": []}'.encode("utf-16")])
        sender, _, _ = self.make_sender(response)
        result = sender.send_chat(OutboundMessage("twitch", "hello"))
        self.assertEqual(result.status, "unknown")
        self.assertTrue(response.closed)

    def test_oversized_acknowledgement_is_unknown_and_closed(self):
        response = FakeResponse(chunks=[b"x" * (64 * 1024 + 1)])
        sender, session, _ = self.make_sender(response)
        result = sender.send_chat(OutboundMessage("twitch", "hello"))
        self.assertEqual(result.status, "unknown")
        self.assertTrue(response.closed)
        self.assertTrue(session.calls[0][1]["stream"])

    def test_interrupted_acknowledgement_is_unknown_and_sanitized(self):
        class BrokenResponse(FakeResponse):
            def iter_content(self, chunk_size=4096):
                yield b'{"data":'
                raise requests.ConnectionError("private response detail")
        response = BrokenResponse()
        sender, _, _ = self.make_sender(response)
        result = sender.send_chat(OutboundMessage("twitch", "hello"))
        self.assertEqual(result.status, "unknown")
        self.assertNotIn("private response detail", result.detail)
        self.assertTrue(response.closed)

    def test_unexpected_response_status_error_is_unknown_and_sanitized(self):
        class BrokenStatusResponse(FakeResponse):
            @property
            def status_code(self):
                raise RuntimeError("private status accessor detail")

            @status_code.setter
            def status_code(self, value):
                self._status_code = value

        response = BrokenStatusResponse()
        sender, _, _ = self.make_sender(response)
        result = sender.send_chat(OutboundMessage("twitch", "hello"))
        self.assertEqual(result.status, "unknown")
        self.assertNotIn("private status accessor detail", result.detail)
        self.assertTrue(response.closed)

    def test_unexpected_response_body_error_is_unknown_and_sanitized(self):
        class BrokenBodyResponse(FakeResponse):
            def iter_content(self, chunk_size=4096):
                raise RuntimeError("private body reader detail")
                yield b""

        response = BrokenBodyResponse()
        sender, _, _ = self.make_sender(response)
        result = sender.send_chat(OutboundMessage("twitch", "hello"))
        self.assertEqual(result.status, "unknown")
        self.assertNotIn("private body reader detail", result.detail)
        self.assertTrue(response.closed)

    def test_rejected_http_response_is_closed_without_reading_body(self):
        response = FakeResponse(status=403, chunks=[b"must not parse"])
        sender, _, _ = self.make_sender(response)
        result = sender.send_chat(OutboundMessage("twitch", "hello"))
        self.assertEqual(result.status, "permanent_failure")
        self.assertIn("authorization", result.detail)
        self.assertTrue(response.closed)

    def test_rejected_acknowledgement_is_not_reported_as_sent(self):
        sender, _, _ = self.make_sender(FakeResponse(payload={"data": [{"is_sent": False}]}))
        self.assertEqual(sender.send_chat(OutboundMessage("twitch", "hello")).status, "rejected")

    def test_rejected_acknowledgement_exposes_sanitized_helix_drop_reason(self):
        sender, _, _ = self.make_sender(FakeResponse(payload={"data": [{
            "is_sent": False,
            "drop_reason": {
                "code": "automod_held",
                "message": "Message\\nheld\\tfor review " + ("x" * 300),
            },
        }]}))
        result = sender.send_chat(OutboundMessage("twitch", "hello"))
        self.assertEqual(result.status, "rejected")
        self.assertIn("automod_held", result.detail)
        self.assertIn("Message held for review", result.detail)
        self.assertNotIn("\\n", result.detail)
        self.assertLessEqual(len(result.detail), 256)

    def test_rejected_acknowledgement_ignores_malformed_drop_reason(self):
        sender, _, _ = self.make_sender(FakeResponse(payload={"data": [{
            "is_sent": False, "drop_reason": {"code": "BAD CODE", "message": 123},
        }]}))
        result = sender.send_chat(OutboundMessage("twitch", "hello"))
        self.assertEqual(result.status, "rejected")
        self.assertNotIn("BAD CODE", result.detail)

    def test_malformed_authorization_metadata_fails_before_network(self):
        cases = [
            None,
            {"connected": True, "user_id": "bot-1", "scopes": "user:write:chat"},
            {"connected": True, "user_id": "bot-1", "scopes": ["user:write:chat extra"]},
            {"connected": 1, "user_id": "bot-1", "scopes": ["user:write:chat"]},
            {"connected": True, "user_id": "", "scopes": ["user:write:chat"]},
            {"connected": True, "user_id": 123, "scopes": ["user:write:chat"]},
        ]
        for metadata in cases:
            with self.subTest(metadata=metadata):
                tokens = FakeTokens()
                tokens.store.status = lambda metadata=metadata: metadata
                sender, session, _ = self.make_sender(tokens=tokens)
                result = sender.send_chat(OutboundMessage("twitch", "hello"))
                self.assertEqual(result.status, "permanent_failure")
                self.assertEqual(session.calls, [])

    def test_unreadable_or_corrupt_token_store_fails_safely_before_network(self):
        for error in (OSError("private filesystem detail"), ValueError("private corrupt data")):
            with self.subTest(error=type(error).__name__):
                tokens = FakeTokens()
                def fail_status(error=error):
                    raise error
                tokens.store.status = fail_status
                sender, session, _ = self.make_sender(tokens=tokens)
                result = sender.send_chat(OutboundMessage("twitch", "hello"))
                self.assertEqual(result.status, "permanent_failure")
                self.assertNotIn("private", result.detail)
                self.assertEqual(session.calls, [])

    def test_unexpected_authorization_provider_errors_fail_safely_before_network(self):
        class BrokenTokens(FakeTokens):
            def get_valid_access_token(self):
                self.calls += 1
                raise RuntimeError("private provider implementation detail")

        tokens = BrokenTokens()
        sender, session, _ = self.make_sender(tokens=tokens)
        result = sender.send_chat(OutboundMessage("twitch", "hello"))
        self.assertEqual(result.status, "permanent_failure")
        self.assertNotIn("private provider implementation detail", result.detail)
        self.assertEqual(session.calls, [])

        tokens = FakeTokens()
        def broken_status():
            raise RuntimeError("private metadata implementation detail")
        tokens.store.status = broken_status
        sender, session, _ = self.make_sender(tokens=tokens)
        result = sender.send_chat(OutboundMessage("twitch", "hello"))
        self.assertEqual(result.status, "permanent_failure")
        self.assertNotIn("private metadata implementation detail", result.detail)
        self.assertEqual(session.calls, [])

    def test_missing_scope_fails_before_network(self):
        tokens = FakeTokens()
        tokens.store.value["scopes"] = ["user:read:chat"]
        sender, session, _ = self.make_sender(tokens=tokens)
        result = sender.send_chat(OutboundMessage("twitch", "hello"))
        self.assertEqual(result.status, "permanent_failure")
        self.assertEqual(session.calls, [])

    def test_transient_token_refresh_failure_is_retryable_before_send(self):
        class TransientTokens(FakeTokens):
            def get_valid_access_token(self):
                self.calls += 1
                raise TwitchUserOAuthTransientError("private refresh details")
        tokens = TransientTokens()
        sender, session, _ = self.make_sender(tokens=tokens)
        result = sender.send_chat(OutboundMessage("twitch", "hello"))
        self.assertEqual(result.status, "retryable_failure")
        self.assertNotIn("private refresh details", result.detail)
        self.assertEqual(session.calls, [])

    def test_empty_or_non_string_access_token_fails_before_network(self):
        for token in ("", "   ", None, 123):
            with self.subTest(token=token):
                tokens = FakeTokens(token=token)
                sender, session, _ = self.make_sender(tokens=tokens)
                result = sender.send_chat(OutboundMessage("twitch", "hello"))
                self.assertEqual(result.status, "permanent_failure")
                self.assertEqual(session.calls, [])

    def test_permanent_token_failure_is_not_retryable(self):
        class RejectedTokens(FakeTokens):
            def get_valid_access_token(self):
                self.calls += 1
                raise TwitchUserOAuthError("private authorization details")
        tokens = RejectedTokens()
        sender, session, _ = self.make_sender(tokens=tokens)
        result = sender.send_chat(OutboundMessage("twitch", "hello"))
        self.assertEqual(result.status, "permanent_failure")
        self.assertNotIn("private authorization details", result.detail)
        self.assertEqual(session.calls, [])

    def test_connection_failure_after_send_begins_is_unknown(self):
        sender, session, _ = self.make_sender(error=requests.ConnectionError("sensitive transport detail"))
        result = sender.send_chat(OutboundMessage("twitch", "hello"))
        self.assertEqual(result.status, "unknown")
        self.assertNotIn("sensitive transport detail", result.detail)
        self.assertEqual(len(session.calls), 1)
    def test_unexpected_session_error_is_unknown_and_sanitized(self):
        sender, session, _ = self.make_sender(
            error=RuntimeError("private custom transport failure")
        )
        result = sender.send_chat(OutboundMessage("twitch", "hello"))
        self.assertEqual(result.status, "unknown")
        self.assertNotIn("private custom transport failure", result.detail)
        self.assertEqual(len(session.calls), 1)

    def test_timeout_is_unknown_to_prevent_unsafe_retry(self):
        sender, _, _ = self.make_sender(error=requests.Timeout("sensitive"))
        result = sender.send_chat(OutboundMessage("twitch", "hello"))
        self.assertEqual(result.status, "unknown")
        self.assertNotIn("sensitive", result.detail)

    def test_rate_limit_is_retryable(self):
        sender, _, _ = self.make_sender(FakeResponse(status=429))
        self.assertEqual(sender.send_chat(OutboundMessage("twitch", "hello")).status,
                         "retryable_failure")

    def test_rate_limit_exposes_bounded_retry_after_header(self):
        sender, _, _ = self.make_sender(FakeResponse(status=429, headers={"Retry-After": "12"}))
        result = sender.send_chat(OutboundMessage("twitch", "hello"))
        self.assertEqual(result.status, "retryable_failure")
        self.assertIn("12 seconds", result.detail)
        self.assertEqual(result.retry_after_seconds, 12.0)

    def test_rate_limit_headers_are_read_case_insensitively(self):
        for headers, expected in (
            ({"retry-after": "14"}, 14.0),
            ({"RETRY-AFTER": "15"}, 15.0),
        ):
            with self.subTest(headers=headers):
                sender, _, _ = self.make_sender(FakeResponse(status=429, headers=headers))
                result = sender.send_chat(OutboundMessage("twitch", "hello"))
                self.assertEqual(result.retry_after_seconds, expected)

    def test_helix_reset_header_is_read_case_insensitively(self):
        import time
        sender, _, _ = self.make_sender(FakeResponse(
            status=429, headers={"ratelimit-reset": str(int(time.time()) + 20)},
        ))
        result = sender.send_chat(OutboundMessage("twitch", "hello"))
        self.assertEqual(result.status, "retryable_failure")
        self.assertIsNotNone(result.retry_after_seconds)
        self.assertGreater(result.retry_after_seconds, 0)

    def test_cooldown_health_reports_only_remaining_duration(self):
        sender, _, _ = self.make_sender(
            FakeResponse(status=429, headers={"Retry-After": "30"}),
        )
        sender.send_chat(OutboundMessage("twitch", "first"))
        health = sender.cooldown_health()
        self.assertTrue(health["active"])
        self.assertGreater(health["remaining_seconds"], 0)
        self.assertLessEqual(health["remaining_seconds"], 30)
        self.assertEqual(set(health), {"active", "remaining_seconds"})

    def test_cooldown_health_never_rounds_positive_time_to_zero(self):
        from unittest.mock import patch
        sender, _, _ = self.make_sender()
        with sender._cooldown_lock:
            sender._cooldown_until = 100.08
        with patch("twitch_chat_sender.time.monotonic", return_value=100.04):
            health = sender.cooldown_health()
        self.assertEqual(health, {"active": True, "remaining_seconds": 0.1})

    def test_concurrent_send_waits_for_429_cooldown_before_posting(self):
        entered_post = threading.Event()
        release_post = threading.Event()

        class BlockingRateLimitSession:
            def __init__(self):
                self.calls = []

            def post(self, url, **kwargs):
                self.calls.append((url, kwargs))
                if len(self.calls) == 1:
                    entered_post.set()
                    if not release_post.wait(2):
                        raise AssertionError("timed out waiting to release first send")
                    return FakeResponse(status=429, headers={"Retry-After": "60"})
                return FakeResponse()

        session = BlockingRateLimitSession()
        sender = TwitchChatSender("client-1", FakeTokens(), "channel-1", session=session)
        results = []
        first = threading.Thread(target=lambda: results.append(
            sender.send_chat(OutboundMessage("twitch", "first"))
        ))
        second = threading.Thread(target=lambda: results.append(
            sender.send_chat(OutboundMessage("twitch", "second"))
        ))
        first.start()
        self.assertTrue(entered_post.wait(2))
        second.start()
        release_post.set()
        first.join(2)
        second.join(2)
        self.assertFalse(first.is_alive())
        self.assertFalse(second.is_alive())
        self.assertEqual(len(session.calls), 1)
        self.assertCountEqual([result.status for result in results], ["retryable_failure"])
        self.assertTrue(all(result.retry_after_seconds is not None for result in results))

    def test_rate_limit_cooldown_blocks_followup_http_posts(self):
        sender, session, _ = self.make_sender(
            FakeResponse(status=429, headers={"Retry-After": "30"}),
        )
        first = sender.send_chat(OutboundMessage("twitch", "first"))
        self.assertEqual(first.retry_after_seconds, 30.0)
        second = sender.send_chat(OutboundMessage("twitch", "second"))
        self.assertEqual(second.status, "retryable_failure")
        self.assertIsNotNone(second.retry_after_seconds)
        self.assertGreater(second.retry_after_seconds, 0)
        self.assertIn("cooldown is active", second.detail)
        self.assertEqual(len(session.calls), 1)

    def test_rate_limit_accepts_http_date_retry_after(self):
        from datetime import datetime, timedelta, timezone
        from email.utils import format_datetime

        retry_at = datetime.now(timezone.utc) + timedelta(seconds=20)
        sender, _, _ = self.make_sender(FakeResponse(
            status=429, headers={"Retry-After": format_datetime(retry_at, usegmt=True)},
        ))
        result = sender.send_chat(OutboundMessage("twitch", "hello"))
        self.assertEqual(result.status, "retryable_failure")
        self.assertIsNotNone(result.retry_after_seconds)
        self.assertGreater(result.retry_after_seconds, 0)
        self.assertLessEqual(result.retry_after_seconds, 20)

    def test_rate_limit_rejects_stale_or_unbounded_http_date_retry_after(self):
        from datetime import datetime, timedelta, timezone
        from email.utils import format_datetime

        stale = format_datetime(datetime.now(timezone.utc) - timedelta(seconds=5), usegmt=True)
        distant = format_datetime(datetime.now(timezone.utc) + timedelta(days=2), usegmt=True)
        for value in (stale, distant):
            with self.subTest(value=value):
                sender, _, _ = self.make_sender(FakeResponse(
                    status=429, headers={"Retry-After": value},
                ))
                result = sender.send_chat(OutboundMessage("twitch", "hello"))
                self.assertEqual(result.status, "retryable_failure")
                self.assertIsNone(result.retry_after_seconds)

    def test_rate_limit_uses_helix_reset_header_when_retry_after_missing(self):
        import time
        sender, _, _ = self.make_sender(FakeResponse(
            status=429, headers={"Ratelimit-Reset": str(int(time.time()) + 20)},
        ))
        result = sender.send_chat(OutboundMessage("twitch", "hello"))
        self.assertEqual(result.status, "retryable_failure")
        self.assertIn("seconds", result.detail)
        self.assertGreaterEqual(result.retry_after_seconds, 0)
        self.assertLessEqual(result.retry_after_seconds, 20)

    def test_rate_limit_ignores_invalid_or_unbounded_cooldown_headers(self):
        for headers in ({"Retry-After": "tomorrow"}, {"Retry-After": "999999"}):
            with self.subTest(headers=headers):
                sender, _, _ = self.make_sender(FakeResponse(status=429, headers=headers))
                result = sender.send_chat(OutboundMessage("twitch", "hello"))
                self.assertEqual(result.status, "retryable_failure")
                self.assertIn("approximately 1 seconds", result.detail)
                self.assertEqual(result.retry_after_seconds, 1.0)
                self.assertTrue(sender.cooldown_health()["active"])

    def test_headerless_rate_limits_back_off_progressively_and_reset_after_success(self):
        sender, session, _ = self.make_sender(
            FakeResponse(status=429, headers={"Retry-After": "invalid"}),
        )
        expected = (1.0, 2.0, 4.0)
        for delay in expected:
            with self.subTest(delay=delay):
                with sender._cooldown_lock:
                    sender._cooldown_until = 0.0
                result = sender.send_chat(OutboundMessage("twitch", "hello"))
                self.assertEqual(result.status, "retryable_failure")
                self.assertEqual(result.retry_after_seconds, delay)
        with sender._cooldown_lock:
            sender._cooldown_until = 0.0
        session.response = FakeResponse(status=200)
        delivered = sender.send_chat(OutboundMessage("twitch", "recovered"))
        self.assertEqual(delivered.status, "sent")
        with sender._cooldown_lock:
            self.assertEqual(sender._fallback_rate_limit_delay, 1.0)
            sender._cooldown_until = 0.0
        session.response = FakeResponse(status=429, headers={"Retry-After": "invalid"})
        after_recovery = sender.send_chat(OutboundMessage("twitch", "again"))
        self.assertEqual(after_recovery.retry_after_seconds, 1.0)
        self.assertEqual(len(session.calls), 5)

    def test_non_twitch_platform_is_rejected(self):
        sender, _, _ = self.make_sender()
        result = sender.send_chat(OutboundMessage("kick", "hello"))
        self.assertEqual(result.status, "permanent_failure")


    def test_broadcaster_401_reports_selected_account_not_bot(self):
        broadcaster = FakeTokens("broadcaster-token")
        broadcaster.store.value["user_id"] = "channel-1"
        sender = TwitchChatSender(
            "client-1", FakeTokens(), "channel-1",
            broadcaster_token_provider=broadcaster,
            session=FakeSession(FakeResponse(status=401)),
        )
        result = sender.send_chat(OutboundMessage("twitch", "hello", bot=False))
        self.assertEqual(result.status, "permanent_failure")
        self.assertEqual(result.detail, "Twitch rejected the selected broadcaster account authorization.")

    def test_authentication_and_policy_failures_are_not_retryable(self):
        for status, expected in ((401, "permanent_failure"), (403, "permanent_failure"), (400, "rejected"), (422, "rejected")):
            with self.subTest(status=status):
                sender, _, _ = self.make_sender(FakeResponse(status=status))
                self.assertEqual(sender.send_chat(OutboundMessage("twitch", "hello")).status, expected)

    def test_timeout_and_too_early_responses_are_unknown_to_prevent_duplicate_posts(self):
        for status in (408, 425):
            with self.subTest(status=status):
                sender, session, _ = self.make_sender(FakeResponse(status=status))
                result = sender.send_chat(OutboundMessage("twitch", "hello"))
                self.assertEqual(result.status, "unknown")
                self.assertEqual(len(session.calls), 1)

    def test_server_failure_is_unknown_to_prevent_duplicate_posts(self):
        sender, _, _ = self.make_sender(FakeResponse(status=503))
        self.assertEqual(sender.send_chat(OutboundMessage("twitch", "hello")).status,
                         "unknown")

    def test_confirmed_send_with_malformed_message_id_remains_sent(self):
        for message_id in ("bad\nidentifier", "x" * 257, "\ud800", 123, None):
            with self.subTest(message_id=repr(message_id)):
                sender, _, _ = self.make_sender(FakeResponse(payload={
                    "data": [{"is_sent": True, "message_id": message_id}],
                }))
                result = sender.send_chat(OutboundMessage("twitch", "hello"))
                self.assertEqual(result.status, "sent")
                self.assertIsNone(result.delivery_id)

    def test_ambiguous_or_malformed_acknowledgement_is_unknown(self):
        for payload in ({}, {"data": []}, {"data": [{"is_sent": "true"}]}):
            with self.subTest(payload=payload):
                sender, _, _ = self.make_sender(FakeResponse(payload=payload))
                self.assertEqual(sender.send_chat(OutboundMessage("twitch", "hello")).status, "unknown")


if __name__ == "__main__":
    unittest.main()
