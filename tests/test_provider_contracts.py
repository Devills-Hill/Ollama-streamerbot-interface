import unittest

from provider_contracts import (
    Capability, DeliveryResult, NormalizedEvent, OutboundMessage, ProviderAdapter, ProviderError, ProviderHealth, ProviderIdentity, ProviderLifecycleState, ViewerIdentity,
)


class ProviderContractTests(unittest.TestCase):
    def test_provider_adapter_protocol_includes_explicit_chat_delivery(self):
        class Adapter:
            identity = ProviderIdentity("test", "twitch", "account-1")
            def connect(self): pass
            def disconnect(self): pass
            def capabilities(self): return []
            def send_chat(self, message): return DeliveryResult("test", message.platform, "sent")

        self.assertIsInstance(Adapter(), ProviderAdapter)
        self.assertEqual(
            Adapter().send_chat(OutboundMessage("twitch", "hello")).status,
            "sent",
        )

    def test_provider_health_preserves_reconnecting_and_handoff_states(self):
        for state in (ProviderLifecycleState.RECONNECTING, ProviderLifecycleState.HANDOFF):
            health = ProviderHealth(
                provider="native", platform="twitch", account_id="broadcaster-1",
                state=state, last_operation="connect", updated_at_monotonic=1.0,
            )
            self.assertEqual(health.to_dict()["state"], state.value)

    def test_shared_text_contracts_reject_delete_control_character(self):
        # DEL is a control character too; reject it consistently for every
        # identity/diagnostic field that passes through _bounded_text.
        with self.assertRaises(ValueError):
            ProviderIdentity("native\x7f", "twitch", "account-1")
        with self.assertRaises(ValueError):
            NormalizedEvent(
                provider="native", platform="twitch\x7f", event_type="chat.message",
                channel_id=None, actor_id=None, occurred_at=None, delivery_id=None, data={},
            )
        with self.assertRaises(ValueError):
            ProviderError("native", "twitch", "internal", "failure", "safe", False, "req\x7fid")
        with self.assertRaises(ValueError):
            DeliveryResult("native", "twitch", "unknown", delivery_id="delivery\x7fid")
        with self.assertRaises(ValueError):
            ViewerIdentity("native", "twitch", "account-1", "user-1", login="bad\x7fname")

    def test_delivery_result_validates_retry_after_metadata(self):
        retry = DeliveryResult("native", "twitch", "retryable_failure",
                               retry_after_seconds=12)
        self.assertEqual(retry.retry_after_seconds, 12.0)
        for value in (-1, 86401, float("inf"), float("nan"), True):
            with self.subTest(value=value), self.assertRaises(ValueError):
                DeliveryResult("native", "twitch", "retryable_failure",
                               retry_after_seconds=value)
        with self.assertRaises(ValueError):
            DeliveryResult("native", "twitch", "unknown", retry_after_seconds=1)

    def test_identity_requires_all_stable_dimensions(self):
        identity = ProviderIdentity("native", "twitch", "broadcaster-1")
        self.assertEqual(identity.platform, "twitch")
        with self.assertRaises(ValueError):
            ProviderIdentity("native", "twitch", "")

    def test_normalized_event_does_not_infer_delivery_account_from_channel(self):
        event = NormalizedEvent(
            provider="native", platform="twitch", event_type="chat.message",
            channel_id="channel-1", account_id=None, actor_id="viewer-1",
            occurred_at=None, delivery_id="event-123", data={"text": "hello"},
        )
        self.assertEqual(event.delivery_id, "event-123")
        self.assertIsNone(event.deduplication_key)

    def test_normalized_event_exposes_account_scoped_actor_identity(self):
        event = NormalizedEvent(
            provider="native", platform="twitch", event_type="chat.message",
            channel_id="channel-display-scope", account_id="broadcaster-account",
            actor_id="viewer-1", occurred_at=None, delivery_id="delivery-1", data={},
        )
        actor = event.actor_identity
        self.assertIsInstance(actor, ViewerIdentity)
        self.assertEqual(actor.account_id, "broadcaster-account")
        self.assertEqual(actor.user_id, "viewer-1")
        self.assertEqual(actor.key,
                         '["native","twitch","broadcaster-account","viewer-1"]')

    def test_normalized_event_does_not_infer_actor_identity_from_channel_id(self):
        event = NormalizedEvent(
            provider="native", platform="twitch", event_type="chat.message",
            channel_id="channel-1", account_id=None, actor_id="viewer-1",
            occurred_at=None, delivery_id=None, data={},
        )
        self.assertIsNone(event.actor_identity)

    def test_normalized_event_without_actor_has_no_actor_identity(self):
        event = NormalizedEvent(
            provider="native", platform="twitch", event_type="chat.message",
            channel_id="channel-1", account_id="account-1", actor_id=None,
            occurred_at=None, delivery_id=None, data={},
        )
        self.assertIsNone(event.actor_identity)

    def test_explicit_account_identity_scopes_delivery_independently_of_channel(self):
        event = NormalizedEvent(
            provider="native", platform="twitch", event_type="chat.message",
            channel_id="channel-display-scope", account_id="broadcaster-account",
            actor_id="viewer-1", occurred_at=None, delivery_id="delivery-1", data={},
        )
        self.assertEqual(event.deduplication_key,
                         '["native","twitch","broadcaster-account","delivery-1"]')

    def test_missing_account_and_channel_identity_has_no_delivery_key(self):
        event = NormalizedEvent(
            provider="native", platform="twitch", event_type="chat.message",
            channel_id=None, account_id=None, actor_id=None, occurred_at=None,
            delivery_id="delivery-1", data={},
        )
        self.assertIsNone(event.deduplication_key)

    def test_normalized_event_detaches_nested_provider_payload_containers(self):
        source = {"message": {"text": "original"}, "tags": ["first"]}
        event = NormalizedEvent(
            provider="native", platform="twitch", event_type="chat.message",
            channel_id="channel-1", actor_id="viewer-1", occurred_at=None,
            delivery_id="event-copy", data=source,
        )
        source["message"]["text"] = "mutated"
        source["tags"].append("second")
        self.assertEqual(event.data["message"]["text"], "original")
        self.assertEqual(event.data["tags"], ["first"])
        exposed = event.data
        exposed["message"]["text"] = "mutated through event"
        exposed["tags"].append("third")
        self.assertEqual(event.data["message"]["text"], "original")
        self.assertEqual(event.data["tags"], ["first"])


    def test_normalized_event_preserves_dataclass_serialization_and_introspection(self):
        from dataclasses import asdict, fields, replace

        event = self._event_for_serialization()
        serialized = asdict(event)
        self.assertEqual(serialized["data"], {"nested": {"value": 7}})
        self.assertNotIn("_data_json", serialized)
        self.assertNotIn("_data_json", {item.name for item in fields(event)})
        cloned = replace(event)
        self.assertEqual(cloned.data, event.data)
        serialized["data"]["nested"]["value"] = 99
        self.assertEqual(event.data["nested"]["value"], 7)

    @staticmethod
    def _event_for_serialization():
        return NormalizedEvent(
            provider="native", platform="twitch", event_type="chat.message",
            channel_id="channel-1", actor_id="viewer-1", occurred_at=None,
            delivery_id="serialize-1", data={"nested": {"value": 7}},
        )


    def test_deduplication_key_encodes_provider_dimensions_without_delimiter_collisions(self):
        common = dict(account_id="account-1", event_type="chat.message",
                      channel_id=None, actor_id=None, occurred_at=None,
                      delivery_id="delivery", data={})
        first = NormalizedEvent(provider="native:compat", platform="twitch", **common)
        second = NormalizedEvent(provider="native", platform="compat:twitch", **common)
        self.assertNotEqual(first.deduplication_key, second.deduplication_key)
        self.assertEqual(
            first.deduplication_key,
            '["native:compat","twitch","account-1","delivery"]',
        )

    def test_deduplication_key_uses_explicit_account_not_channel_resource(self):
        common = dict(provider="native", platform="twitch", account_id="account-1",
                      event_type="chat.message", actor_id=None, occurred_at=None,
                      delivery_id="same-provider-id", data={})
        first = NormalizedEvent(channel_id="channel-a", **common)
        same_channel = NormalizedEvent(channel_id="channel-a", **common)
        other_channel = NormalizedEvent(channel_id="channel-b", **common)
        self.assertEqual(first.deduplication_key, same_channel.deduplication_key)
        self.assertEqual(first.deduplication_key, other_channel.deduplication_key)

    def test_deduplication_key_is_unavailable_without_explicit_account(self):
        event = NormalizedEvent(
            provider="native", platform="twitch", event_type="chat.message",
            channel_id="channel-a", actor_id=None, occurred_at=None,
            delivery_id="same-provider-id", data={},
        )
        self.assertIsNone(event.deduplication_key)

    def test_missing_delivery_id_does_not_fabricate_dedupe_key(self):
        event = NormalizedEvent(
            provider="compat", platform="twitch", event_type="chat.message",
            channel_id="channel-1", actor_id=None, occurred_at=None,
            delivery_id=None, data={},
        )
        self.assertIsNone(event.deduplication_key)

    def test_outbound_message_rejects_control_characters_and_surrogates(self):
        for invalid in ("hello\x00world", "hello\nworld", "hello\x7fworld", "hello\ud800world"):
            with self.subTest(message=repr(invalid)), self.assertRaises(ValueError):
                OutboundMessage("twitch", invalid)


    def test_outbound_message_validates_optional_reply_parent_identity(self):
        message = OutboundMessage("twitch", "hello", reply_parent_message_id="parent-1", reply_channel_id="123456")
        self.assertEqual(message.reply_parent_message_id, "parent-1")
        self.assertEqual(message.reply_channel_id, "123456")
        with self.assertRaises(ValueError):
            OutboundMessage("twitch", "hello", reply_parent_message_id="")
        legacy = OutboundMessage("twitch", "hello", reply_parent_message_id="parent-only")
        self.assertIsNone(legacy.reply_channel_id)
        with self.assertRaises(ValueError):
            OutboundMessage("twitch", "hello", reply_channel_id="channel-only")

    def test_rejects_bad_version_payload_and_oversized_data(self):
        values = dict(provider="native", platform="twitch", event_type="chat.message",
                      channel_id="c", actor_id=None, occurred_at=None,
                      delivery_id=None, data={})
        for invalid_version in (2, 1.0, "1", True):
            with self.subTest(version=invalid_version):
                with self.assertRaises(ValueError):
                    NormalizedEvent(**values, version=invalid_version)
        with self.assertRaises(ValueError):
            NormalizedEvent(**{**values, "data": {"bad": object()}})
        with self.assertRaises(ValueError):
            NormalizedEvent(**{**values, "data": {"text": "x" * 17000}})
        deeply_nested = {}
        cursor = deeply_nested
        for _ in range(1500):
            child = {}
            cursor["child"] = child
            cursor = child
        with self.assertRaises(ValueError):
            NormalizedEvent(**{**values, "data": deeply_nested})

    def test_capability_states_are_explicit(self):
        self.assertEqual(Capability("chat.output", "unknown").state, "unknown")
        with self.assertRaises(ValueError):
            Capability("chat.output", "probably")
        with self.assertRaises(ValueError):
            Capability("chat.output", [])
        self.assertEqual(Capability("chat.output", "supported", "  Ready  ").reason, "Ready")
        for reason in ("unsafe\nreason", "unsafe\x00reason", "unsafe\x7freason", "unsafe\ud800reason"):
            with self.subTest(reason="invalid diagnostic text"), self.assertRaises(ValueError):
                Capability("chat.output", "supported", reason)
        with self.assertRaises(ValueError):
            Capability("chat.output", "supported", "x" * 513)

    def test_provider_error_exposes_bounded_safe_classification(self):
        error = ProviderError(
            "native", "twitch", "rate_limit", "helix_rate_limited",
            "The provider is temporarily rate limiting requests.", True, "request-123",
        )
        self.assertEqual(error.category, "rate_limit")
        self.assertTrue(error.retryable)
        self.assertEqual(error.request_id, "request-123")

    def test_provider_error_rejects_unsafe_or_ambiguous_contract_values(self):
        values = ("native", "twitch", "internal", "provider_failure", "Request failed", False)
        for field, value in (("category", "maybe"), ("code", ""), ("message", ""), ("retryable", 1)):
            kwargs = dict(zip(("provider", "platform", "category", "code", "message", "retryable"), values))
            kwargs[field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                ProviderError(**kwargs)
        with self.assertRaises(ValueError):
            ProviderError("native", "twitch", "internal", "x", "y" * 513, False)
        with self.assertRaises(ValueError):
            ProviderError("native", "twitch", "internal", "x", "failed\nsecret", False)

    def test_provider_health_contract_serializes_lifecycle_and_error(self):
        error = ProviderError("native", "twitch", "unavailable", "TimeoutError", "Provider transport is temporarily unavailable.", True)
        health = ProviderHealth(
            "native", "twitch", "channel-1", ProviderLifecycleState.ERROR,
            "connect", 12.5, "TimeoutError", error,
        )
        snapshot = health.to_dict()
        self.assertEqual(snapshot["state"], "error")
        self.assertEqual(snapshot["last_error_detail"]["category"], "unavailable")
        self.assertTrue(snapshot["last_error_detail"]["retryable"])

    def test_provider_health_rejects_invalid_state_timestamp_and_mismatched_error(self):
        base = dict(provider="native", platform="twitch", account_id="channel-1",
                    state=ProviderLifecycleState.REGISTERED, last_operation="register",
                    updated_at_monotonic=1.0)
        for timestamp in (float("nan"), float("inf"), -1.0, True):
            with self.subTest(timestamp=timestamp), self.assertRaises(ValueError):
                ProviderHealth(**{**base, "updated_at_monotonic": timestamp})
        with self.assertRaises(ValueError):
            ProviderHealth(**{**base, "state": "unknown"})
        wrong_identity = ProviderError("other", "twitch", "internal", "Failure", "Failed safely", False)
        with self.assertRaises(ValueError):
            ProviderHealth(**{**base, "last_error_detail": wrong_identity})

    def test_delivery_result_has_bounded_known_status(self):
        result = DeliveryResult("native", "twitch", "sent", "msg-1", "  Delivered  ")
        self.assertEqual(result.status, "sent")
        self.assertEqual(result.detail, "Delivered")
        for status in ("maybe", [], None):
            with self.subTest(status=status), self.assertRaises(ValueError):
                DeliveryResult("native", "twitch", status)
        for detail in ("provider\nsecret", "provider\x00secret", "provider\x7fsecret", "provider\ud800secret"):
            with self.subTest(detail="invalid diagnostic text"), self.assertRaises(ValueError):
                DeliveryResult("native", "twitch", "unknown", detail=detail)
        with self.assertRaises(ValueError):
            DeliveryResult("native", "twitch", "unknown", detail="x" * 513)

    def test_error_and_health_contracts_reject_untyped_enum_fields(self):
        with self.assertRaises(ValueError):
            ProviderError("native", "twitch", [], "Failure", "Safe message", False)
        base = dict(provider="native", platform="twitch", account_id="channel-1",
                    state=ProviderLifecycleState.REGISTERED, last_operation="register",
                    updated_at_monotonic=1.0)
        with self.assertRaises(ValueError):
            ProviderHealth(**{**base, "last_operation": []})


    def test_outbound_message_validates_platform_and_bounded_text(self):
        message = OutboundMessage(platform="twitch", message="hello")
        self.assertEqual(message.message, "hello")
        with self.assertRaises(ValueError):
            OutboundMessage(platform="unknown", message="hello")
        with self.assertRaises(ValueError):
            OutboundMessage(platform="twitch", message=" ")
        with self.assertRaises(ValueError):
            OutboundMessage(platform="twitch", message="x" * 4097)


    def test_viewer_identity_validates_and_preserves_provider_scope(self):
        identity = ViewerIdentity(
            provider="native", platform="twitch", account_id="channel-1", user_id="123456",
            login="ExampleUser", display_name="Example User",
        )
        self.assertEqual(identity.user_id, "123456")
        self.assertEqual(identity.platform, "twitch")
        with self.assertRaises(ValueError):
            ViewerIdentity(provider="native", platform="twitch", account_id="channel-1", user_id="")
        with self.assertRaises(ValueError):
            ViewerIdentity(provider="native", platform="twitch", account_id="channel-1", user_id="123", login="x" * 65)


    def test_viewer_identity_key_is_scoped_to_provider_account_and_immutable_user_id(self):
        first = ViewerIdentity("native", "twitch", "account-a", "user-1", login="same-name")
        same = ViewerIdentity("native", "twitch", "account-a", "user-1", login="renamed")
        other_account = ViewerIdentity("native", "twitch", "account-b", "user-1", login="same-name")
        other_user = ViewerIdentity("native", "twitch", "account-a", "user-2", login="same-name")
        self.assertEqual(first.key, same.key)
        self.assertNotEqual(first.key, other_account.key)
        self.assertNotEqual(first.key, other_user.key)
        with self.assertRaises(ValueError):
            ViewerIdentity("native", "twitch", "", "user-1")

    def test_resource_identity_is_scoped_to_provider_platform_and_account(self):
        from provider_contracts import ProviderResourceIdentity

        first = ProviderResourceIdentity("native", "twitch", "account-a", "reward", "42")
        same = ProviderResourceIdentity("native", "twitch", "account-a", "reward", "42")
        other_account = ProviderResourceIdentity("native", "twitch", "account-b", "reward", "42")
        other_type = ProviderResourceIdentity("native", "twitch", "account-a", "command", "42")
        self.assertEqual(first.key, same.key)
        self.assertNotEqual(first.key, other_account.key)
        self.assertNotEqual(first.key, other_type.key)
        with self.assertRaises(ValueError):
            ProviderResourceIdentity("native", "twitch", "account-a", "", "42")

    def test_delivery_identity_requires_provider_issued_account_scoped_id(self):
        from provider_contracts import ProviderDeliveryIdentity

        first = ProviderDeliveryIdentity("native", "twitch", "account-a", "delivery-1")
        same = ProviderDeliveryIdentity("native", "twitch", "account-a", "delivery-1")
        other_account = ProviderDeliveryIdentity("native", "twitch", "account-b", "delivery-1")
        self.assertEqual(first.key, same.key)
        self.assertNotEqual(first.key, other_account.key)
        with self.assertRaises(ValueError):
            ProviderDeliveryIdentity("native", "twitch", "account-a", "")


    def test_normalized_event_deduplication_uses_account_scoped_delivery_contract(self):
        from provider_contracts import ProviderDeliveryIdentity

        event = NormalizedEvent(
            provider="native", platform="twitch", event_type="chat.message",
            channel_id="broadcaster-123", actor_id="viewer-1", occurred_at=None,
            delivery_id="delivery-9", data={},
        )
        expected = ProviderDeliveryIdentity(
            "native", "twitch", "broadcaster-123", "delivery-9"
        ).key
        self.assertEqual(event.deduplication_key, expected)

    def test_normalized_event_without_account_scope_has_no_delivery_key(self):
        event = NormalizedEvent(
            provider="native", platform="twitch", event_type="chat.message",
            channel_id=None, actor_id="viewer-1", occurred_at=None,
            delivery_id="delivery-9", data={},
        )
        self.assertIsNone(event.deduplication_key)


    def test_contract_text_rejects_unpaired_unicode_surrogates(self):
        # Lone surrogates cannot be encoded as UTF-8 and must not escape
        # provider validation as a raw UnicodeEncodeError downstream.
        with self.assertRaises(ValueError):
            ProviderIdentity("native", "twitch", "account-\ud800")

        with self.assertRaises(ValueError):
            NormalizedEvent(
                provider="native", platform="twitch", event_type="chat.message",
                channel_id=None, actor_id=None, occurred_at=None,
                delivery_id=None, data={"message": "bad-\udfff"},
            )

if __name__ == "__main__":
    unittest.main()
