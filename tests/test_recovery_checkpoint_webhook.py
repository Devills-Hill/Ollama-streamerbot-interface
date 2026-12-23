"""Tests for authenticated external recovery checkpoint delivery."""
import hashlib
import hmac
import json
import unittest
from unittest.mock import Mock, patch

import requests

from recovery_checkpoint_webhook import CheckpointWebhookPublisher


def make_checkpoint(sequence=3, head="a" * 64, created_at="2026-12-23T12:00:00+00:00"):
    unsigned = {
        "schema_version": 1, "sequence": sequence, "head": head,
        "created_at": created_at,
    }
    checkpoint_id = hashlib.sha256(
        json.dumps(unsigned, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    ).hexdigest()
    return {**unsigned, "checkpoint_id": checkpoint_id}


CHECKPOINT = make_checkpoint()


class CheckpointWebhookPublisherTests(unittest.TestCase):
    def test_requires_https_and_rejects_unsafe_url_components(self):
        for url in (
            "http://example.com/hook",
            "https://user:pass@example.com/hook",
            "https://example.com/hook#fragment",
            "https://bad host.example/hook",
        ):
            with self.subTest(url=url), self.assertRaises(ValueError):
                CheckpointWebhookPublisher(url, "s" * 32)

    def test_requires_url_and_secret_together_and_strong_secret(self):
        with self.assertRaises(ValueError):
            CheckpointWebhookPublisher("https://example.com/hook", "")
        with self.assertRaises(ValueError):
            CheckpointWebhookPublisher("", "s" * 32)
        with self.assertRaises(ValueError):
            CheckpointWebhookPublisher("https://example.com/hook", "short")

    def test_unconfigured_publisher_is_inert(self):
        publisher = CheckpointWebhookPublisher()
        with patch("recovery_checkpoint_webhook.requests.post") as post:
            state = publisher.publish(CHECKPOINT)
        post.assert_not_called()
        self.assertEqual(state["delivery_state"], "not_configured")
        self.assertFalse(state["configured"])

    def test_delivers_canonical_checkpoint_with_hmac_and_no_redirects(self):
        publisher = CheckpointWebhookPublisher("https://example.com/hook", "s" * 32)
        response = Mock(status_code=204, headers={"X-Invocation-Checkpoint-Ack": CHECKPOINT["checkpoint_id"]})
        with patch("recovery_checkpoint_webhook.requests.post", return_value=response) as post:
            state = publisher.publish(CHECKPOINT)
        args, kwargs = post.call_args
        expected = json.dumps(
            {"schema": "native-invocation-audit-checkpoint/v1", "checkpoint": CHECKPOINT},
            sort_keys=True, separators=(",", ":"), ensure_ascii=False,
        ).encode()
        signature = hmac.new(b"s" * 32, expected, hashlib.sha256).hexdigest()
        self.assertEqual(args[0], "https://example.com/hook")
        self.assertEqual(kwargs["data"], expected)
        self.assertEqual(kwargs["headers"]["X-Invocation-Checkpoint-Signature"], "sha256=" + signature)
        self.assertFalse(kwargs["allow_redirects"])
        self.assertEqual(kwargs["headers"]["Idempotency-Key"], CHECKPOINT["checkpoint_id"])
        self.assertEqual(state["delivery_state"], "delivered")
        self.assertEqual(state["last_sequence"], 3)
        self.assertEqual(state["last_checkpoint_id"], "b" * 64)
        self.assertNotIn("secret", json.dumps(state))
        self.assertNotIn("example.com", json.dumps(state))

    def test_redirect_is_rejected_and_never_followed(self):
        publisher = CheckpointWebhookPublisher("https://example.com/hook", "s" * 32)
        with patch("recovery_checkpoint_webhook.requests.post", return_value=Mock(status_code=307)) as post:
            state = publisher.publish(CHECKPOINT)
        self.assertFalse(post.call_args.kwargs["allow_redirects"])
        self.assertEqual(state["delivery_state"], "failed")
        self.assertEqual(state["last_error_category"], "redirect_rejected")

    def test_timeout_and_network_errors_are_safe_diagnostics(self):
        publisher = CheckpointWebhookPublisher("https://example.com/hook", "s" * 32)
        with patch("recovery_checkpoint_webhook.requests.post", side_effect=requests.Timeout):
            state = publisher.publish(CHECKPOINT)
        self.assertEqual(state["last_error_category"], "timeout")
        with patch("recovery_checkpoint_webhook.requests.post", side_effect=requests.ConnectionError):
            state = publisher.publish(CHECKPOINT)
        self.assertEqual(state["last_error_category"], "network_error")
        self.assertEqual(state["attempts"], 2)

    def test_non_success_response_does_not_claim_delivery(self):
        publisher = CheckpointWebhookPublisher("https://example.com/hook", "s" * 32)
        with patch("recovery_checkpoint_webhook.requests.post", return_value=Mock(status_code=503)):
            state = publisher.publish(CHECKPOINT)
        self.assertEqual(state["delivery_state"], "failed")
        self.assertEqual(state["last_error_category"], "receiver_unavailable")
        self.assertIsNone(state["last_success_at"])


    def test_success_status_without_checkpoint_ack_is_not_delivery(self):
        publisher = CheckpointWebhookPublisher("https://example.com/hook", "s" * 32)
        with patch("recovery_checkpoint_webhook.requests.post", return_value=Mock(status_code=204, headers={})):
            state = publisher.publish(CHECKPOINT)
        self.assertEqual(state["delivery_state"], "failed")
        self.assertEqual(state["last_error_category"], "acknowledgement_missing")
        self.assertIsNone(state["last_success_at"])

    def test_mismatched_checkpoint_ack_is_not_delivery(self):
        publisher = CheckpointWebhookPublisher("https://example.com/hook", "s" * 32)
        with patch("recovery_checkpoint_webhook.requests.post", return_value=Mock(
            status_code=200, headers={"X-Invocation-Checkpoint-Ack": "c" * 64}
        )):
            state = publisher.publish(CHECKPOINT)
        self.assertEqual(state["delivery_state"], "failed")
        self.assertEqual(state["last_error_category"], "acknowledgement_mismatch")
        self.assertIsNone(state["last_success_at"])

    def test_invalid_checkpoint_id_is_rejected_before_network(self):
        publisher = CheckpointWebhookPublisher("https://example.com/hook", "s" * 32)
        with patch("recovery_checkpoint_webhook.requests.post") as post:
            with self.assertRaises(ValueError):
                publisher.publish({"checkpoint_id": "not-a-digest"})
        post.assert_not_called()


    def test_checkpoint_fingerprint_mismatch_is_rejected_before_network(self):
        publisher = CheckpointWebhookPublisher("https://example.com/hook", "s" * 32)
        tampered = dict(CHECKPOINT, head="c" * 64)
        with patch("recovery_checkpoint_webhook.requests.post") as post:
            with self.assertRaises(ValueError):
                publisher.publish(tampered)
        post.assert_not_called()


    def test_checkpoint_sequence_cannot_exceed_audit_record_limit(self):
        publisher = CheckpointWebhookPublisher("https://example.com/hook", "s" * 32)
        with patch("recovery_checkpoint_webhook.requests.post") as post:
            with self.assertRaises(ValueError):
                publisher.publish(make_checkpoint(5001))
        post.assert_not_called()


if __name__ == "__main__":
    unittest.main()
